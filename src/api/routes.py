# from fastapi import APIRouter, UploadFile, File, HTTPException
# from fastapi.responses import JSONResponse
# from pydantic import BaseModel
# import os
# from src.core.downloader import download_specsheet_from_url
# from src.core.gemini_extractor import get_project_name_address_gemini, parse_project_info
# from src.core.address_splitter import parse_address
# from src.core.title_and_address_image import extract_and_save_image

# router = APIRouter()

# TMP_DIR = os.path.join(os.path.dirname(__file__), "../tmp")
# os.makedirs(TMP_DIR, exist_ok=True)

# class FileURLRequest(BaseModel):
#     file_url: str
#     file_name: str

# def process_pdf_and_extract_info(pdf_path: str, file_name: str, file_url: str):
#     gemini_response = get_project_name_address_gemini(pdf_path)
#     project_info = parse_project_info(gemini_response) or {}

#     address = project_info.get("project_address", "")
#     page_number = int(project_info.get("page_number", 1)) - 1  # Gemini gives 1-indexed
#     address_parts = parse_address(address)

#     # Call image extractor (returns paths of full, title, and address images)
#     image_paths = extract_and_save_image(
#         pdf_path=pdf_path,
#         project_name=project_info.get("project_name", ""),
#         project_address=project_info.get("project_address", ""),
#         page_number=page_number
#     )

#     result = {
#         "file_name": file_name,
#         "file_url": file_url,
#         "name": project_info.get("project_name", "") or "",
#         "address_line_1": address_parts["address_line_1"],
#         "address_line_2": "",
#         "country": "USA",
#         "state": address_parts["state"],
#         "city": address_parts["city"],
#         "zip_code": address_parts["zip_code"],
#         "name_image": {
#             "url": image_paths.get("title_image", ""),
#             "page_number": page_number + 1
#         },
#         "address_image": {
#             "url": image_paths.get("address_image", ""),
#             "page_number": page_number + 1
#         },
#         # "confidence": 0.0
#     }

#     if os.path.exists(pdf_path):
#         os.remove(pdf_path)

#     return result

# @router.post("/extract/project_info/")
# async def extract_project_info_from_url(payload: FileURLRequest):
#     local_pdf_path = os.path.join(TMP_DIR, payload.file_name)

#     success, duration, error = download_specsheet_from_url(
#         specsheet_url=payload.file_url,
#         specsheet_local_filepath=local_pdf_path
#     )

#     if not success:
#         raise HTTPException(status_code=400, detail=f"Download failed: {error}")

#     result = process_pdf_and_extract_info(local_pdf_path, payload.file_name, payload.file_url)
#     return JSONResponse(content=result)

# @router.post("/extract/project_info_file/")
# async def extract_project_info_from_file(pdf: UploadFile = File(...)):
#     if not pdf.filename.endswith(".pdf"):
#         raise HTTPException(status_code=400, detail="Only PDF files are supported.")

#     file_path = os.path.join(TMP_DIR, pdf.filename)
#     with open(file_path, "wb") as f:
#         f.write(await pdf.read())

#     result = process_pdf_and_extract_info(file_path, pdf.filename, "")
#     return JSONResponse(content=result)

# === src/api/routes.py ===
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import os
import concurrent.futures
import pdfplumber
import requests
from pdf2image import convert_from_path
from concurrent.futures import ThreadPoolExecutor, as_completed
from multiprocessing import Pool, cpu_count

from src.core.downloader import download_specsheet_from_url
from src.core.gemini_extractor import get_project_name_address_gemini, parse_project_info
from src.core.address_splitter import parse_address
from src.core.pdf_parsing_pdfplumber import extract_text_from_pdf
from src.core.title_and_address_image import extract_and_save_image
from src.utils.state_utils import normalize_state_name
from src.core.pdf_parsing_pdfplumber import extract_text_from_pdf, rotate_pdf_90_degrees


router = APIRouter()

TMP_DIR = os.path.join(os.path.dirname(__file__), "../tmp")
os.makedirs(TMP_DIR, exist_ok=True)

class FileURLRequest(BaseModel):
    file_url: str
    file_name: str
    name_image_signed_s3_url: str
    address_image_signed_s3_url: str

import time


def timed_call(fn, *args, **kwargs):
    start = time.time()
    result = fn(*args, **kwargs)
    end = time.time()
    return {"result": result, "time": end - start}


def convert_pdf_to_images_all_pages(pdf_path, dpi=300):
    return convert_from_path(pdf_path, dpi=dpi)


def extract_text_from_pdf_all_pages(pdf_path):
    import pdfplumber
    result = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            raw_words = page.extract_words()
            words = []
            for w in raw_words:
                words.append({
                    "text": w["text"],
                    "left": w["x0"],
                    "top": w["top"],
                    "width": w["x1"] - w["x0"],
                    "height": w["bottom"] - w["top"]
                })
            result.append({"text": text, "words": words})
    return result

def convert_single_page(pdf_path, page_number, dpi=300):
    """Convert a single page of a PDF to an image."""
    try:
        image = convert_from_path(
            pdf_path,
            dpi=dpi,
            first_page=page_number + 1,
            last_page=page_number + 1
        )[0]
        return (page_number, image)
    except Exception as e:
        print(f"❌ Error converting page {page_number}: {e}")
        return (page_number, None)

def convert_pdf_pages_to_images_parallel(pdf_path, dpi=300, max_workers=4):
    """Convert all pages of a PDF to images using multithreading."""
    with pdfplumber.open(pdf_path) as pdf:
        num_pages = len(pdf.pages)

    images_by_page = {}

    with ThreadPoolExecutor(max_workers=min(max_workers, num_pages)) as executor:
        futures = {
            executor.submit(convert_single_page, pdf_path, i, dpi): i
            for i in range(num_pages)
        }

        for future in as_completed(futures):
            page_number, image = future.result()
            if image:
                images_by_page[page_number] = image

    return images_by_page

def _convert_page(args):
    pdf_path, page_number, dpi = args
    try:
        image = convert_from_path(
            pdf_path,
            dpi=dpi,
            first_page=page_number + 1,
            last_page=page_number + 1,
            thread_count=1  # avoid inner threading
        )[0]
        return (page_number, image)
    except Exception as e:
        print(f"❌ Error converting page {page_number}: {e}")
        return (page_number, None)

def convert_pdf_pages_to_images_multiprocessing(pdf_path, dpi=300, num_processes=None):
    if num_processes is None:
        num_processes = max(cpu_count() - 1, 1)

    with pdfplumber.open(pdf_path) as pdf:
        num_pages = len(pdf.pages)

    args = [(pdf_path, i, dpi) for i in range(num_pages)]

    with Pool(processes=num_processes) as pool:
        results = pool.map(_convert_page, args)

    images_by_page = {page: img for page, img in results if img is not None}
    return images_by_page

def process_pdf_and_extract_info_parallel(pdf_path: str, file_name: str, file_url: str, name_s3_url: str, address_s3_url: str):
    timings = {}
    try:
        t0 = time.time()

        rotated_pdf_path = rotate_pdf_90_degrees(pdf_path)

        # Step 1: Run everything in parallel
        t1 = time.time()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future_images = executor.submit(timed_call, convert_pdf_to_images_all_pages, pdf_path)
            future_text_normal = executor.submit(timed_call, extract_text_from_pdf_all_pages, pdf_path)
            future_text_rotated = executor.submit(timed_call, extract_text_from_pdf_all_pages, rotated_pdf_path)
            future_gemini = executor.submit(timed_call, get_project_name_address_gemini, pdf_path)

            results = concurrent.futures.wait([
                future_images, future_text_normal, future_text_rotated, future_gemini
            ])

        timings["parallel_image_and_text_and_llm"] = time.time() - t1

        images_output = future_images.result()
        text_normal_output = future_text_normal.result()
        text_rotated_output = future_text_rotated.result()
        gemini_output = future_gemini.result()

        timings["image_conversion_time"] = images_output["time"]
        timings["text_extraction_normal_time"] = text_normal_output["time"]
        timings["text_extraction_rotated_time"] = text_rotated_output["time"]
        timings["gemini_latency"] = gemini_output["time"]

        images = images_output["result"]
        words_normal_all = text_normal_output["result"]
        words_rotated_all = text_rotated_output["result"]

        # Step 2: Parse Gemini output
        t2 = time.time()
        gemini_response = gemini_output["result"]
        project_info = parse_project_info(gemini_response) or {}
        name = project_info.get("project_name", "")
        address = project_info.get("project_address", "")
        page_number = int(project_info.get("page_number", 1)) - 1
        location = project_info.get("location", "")
        timings["parse_gemini_response"] = time.time() - t2

        # Step 3: Parse address
        t3 = time.time()
        address_parts = parse_address(address)
        timings["parse_address"] = time.time() - t3

        # Step 4: Validate page number
        t4 = time.time()
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
        valid_page = 0 <= page_number < total_pages
        timings["validate_page_number"] = time.time() - t4

        if not valid_page:
            raise ValueError(f"Invalid page number from Gemini: {page_number+1} out of {total_pages}")

        # Step 5: Bounding box extraction + image crop/save/upload
        t5 = time.time()
        image_result = extract_and_save_image(
            pdf_path=pdf_path,
            project_name=name,
            project_address=address,
            page_number=page_number,
            location=location,
            name_image_signed_s3_url=name_s3_url,
            address_image_signed_s3_url=address_s3_url,
            words_normal=words_normal_all[page_number]["words"],
            words_rotated=words_rotated_all[page_number]["words"],
            rotated_pdf_path=rotated_pdf_path
        )
        timings["extract_and_save_image"] = time.time() - t5
        image_timings = image_result.get("timings", {})
        timings["timing_after_gemini"] = time.time() - t2

        total_time = time.time() - t0

        base_name = os.path.splitext(os.path.basename(pdf_path))[0]
        image_base_path = os.path.join("./h2_images", base_name)
        full_img_path = os.path.abspath(image_base_path + "_full.jpg")
        title_crop_path = os.path.abspath(image_base_path + "_title.jpg")
        address_crop_path = os.path.abspath(image_base_path + "_address.jpg")

        result = {
            "file_name": file_name,
            "file_url": file_url,
            "name": name,
            "address_line_1": address_parts["address_line_1"],
            "address_line_2": "",
            "country": "USA",
            "state": normalize_state_name(address_parts["state"]),
            "city": address_parts["city"],
            "zip_code": address_parts["zip_code"],
            "name_image": {
                "url": name_s3_url,
                "err_msg_name": image_result.get("err_msg_title", ""),
                "page_number": page_number + 1
            },
            "address_image": {
                "url": address_s3_url,
                "err_msg_address": image_result.get("err_msg_address", ""),
                "page_number": page_number + 1
            },
            "name_image_path": title_crop_path,
            "address_image_path": address_crop_path,
            "full_image_path": full_img_path,
            "timings": {
                **timings,
                **image_timings,
                "total_time": total_time
            }
        }

        return result

    except Exception as e:
        return {"error": str(e), "timings": timings}
    finally:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)



@router.post("/extract/project_info/")
async def extract_project_info_from_url(payload: FileURLRequest):
    local_pdf_path = os.path.join(TMP_DIR, payload.file_name)

    success, duration, error = download_specsheet_from_url(
        specsheet_url=payload.file_url,
        specsheet_local_filepath=local_pdf_path
    )

    if not success:
        return JSONResponse(content={"error": f"Download failed: {error}"}, status_code=400)

    result = process_pdf_and_extract_info_parallel(
        local_pdf_path,
        payload.file_name,
        payload.file_url,
        payload.name_image_signed_s3_url,
        payload.address_image_signed_s3_url
    )
    return JSONResponse(content=result)

@router.post("/extract/project_info_file/")
async def extract_project_info_from_file(pdf: UploadFile = File(...)):
    if not pdf.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_path = os.path.join(TMP_DIR, pdf.filename)
    with open(file_path, "wb") as f:
        f.write(await pdf.read())

    # S3 URL placeholders for testing file upload endpoint
    result = process_pdf_and_extract_info_parallel(
        file_path,
        pdf.filename,
        "",
        name_s3_url="",
        address_s3_url=""
    )
    return JSONResponse(content=result)



