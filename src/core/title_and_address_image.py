# import os
# import numpy as np
# from PIL import Image, ImageDraw
# from pdf2image import convert_from_path
# from rapidfuzz import fuzz
# import pdfplumber

# from src.core.pdf_parsing_pdfplumber import extract_text_from_pdf, rotate_pdf_90_degrees


# def normalize(s):
#     return ''.join(c.lower() for c in str(s) if c.isalnum() or c.isspace()).strip()


# def word_center(w):
#     return (w['left'] + w['width'] / 2, w['top'] + w['height'] / 2)


# def distance(p1, p2):
#     return ((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2) ** 0.5


# def remove_outlier_words(word_list):
#     if len(word_list) <= 2:
#         return word_list
#     centers = [word_center(w) for w in word_list]
#     dists = [np.mean([distance(c1, c2) for j, c2 in enumerate(centers) if i != j]) for i, c1 in enumerate(centers)]
#     if len(dists) < 4:
#         return word_list
#     q1, q3 = np.percentile(dists, [25, 75])
#     iqr = q3 - q1
#     lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
#     return [w for w, d in zip(word_list, dists) if lower <= d <= upper] or word_list


# def _compute_bbox(words):
#     return {
#         'x0': min(w['left'] for w in words),
#         'x1': max(w['left'] + w['width'] for w in words),
#         'top': min(w['top'] for w in words),
#         'bottom': max(w['top'] + w['height'] for w in words),
#     }


# def find_bounding_box(words, target_phrase):
#     phrase_tokens = normalize(target_phrase).split()
#     phrase_norm = " ".join(phrase_tokens)
#     n = len(phrase_tokens)
#     word_texts = [normalize(w['text']) for w in words]

#     for i in range(len(word_texts) - n + 1):
#         if word_texts[i:i+n] == phrase_tokens:
#             return _compute_bbox(remove_outlier_words(words[i:i+n]))

#     best_score = 0
#     best_match = None
#     for i in range(len(words)):
#         for j in range(i + 1, min(i + n + 3, len(words) + 1)):
#             window_words = words[i:j]
#             window_text = " ".join(normalize(w['text']) for w in window_words)
#             score = fuzz.token_sort_ratio(window_text, phrase_norm)
#             if score > best_score:
#                 best_score = score
#                 best_match = window_words

#     if best_score >= 80 and best_match:
#         return _compute_bbox(remove_outlier_words(best_match))

#     return None


# def extract_and_save_image(
#     pdf_path,
#     project_name,
#     project_address,
#     page_number,
#     dpi=300,
#     output_image_dir="./title_and_address_images"
# ):
#     os.makedirs(output_image_dir, exist_ok=True)

#     # Extract from original and rotated PDFs
#     text_normal, words_normal, _ = extract_text_from_pdf(pdf_path, page_number)
#     print(text_normal)
#     print("quote" in text_normal.lower())
#     rotated_pdf_path = rotate_pdf_90_degrees(pdf_path)
#     text_rotated, words_rotated, _ = extract_text_from_pdf(rotated_pdf_path, page_number)
#     print("quote" in text_rotated.lower())

#     bbox_name = find_bounding_box(words_normal, project_name)
#     bbox_addr = find_bounding_box(words_normal, project_address)
#     used_rotated = False

#     if not bbox_name and not bbox_addr:
#         bbox_name = find_bounding_box(words_rotated, project_name)
#         bbox_addr = find_bounding_box(words_rotated, project_address)
#         used_rotated = True

#     image = convert_from_path(
#         rotated_pdf_path if used_rotated else pdf_path,
#         dpi=dpi,
#         first_page=page_number + 1,
#         last_page=page_number + 1
#     )[0]

#     with pdfplumber.open(pdf_path) as pdf:
#         page = pdf.pages[page_number]
#         pdf_width, pdf_height = (page.height, page.width) if used_rotated else (page.width, page.height)

#     img_width, img_height = image.size
#     draw = ImageDraw.Draw(image)

#     def scale_bbox(bbox):
#         return [
#             int(bbox['x0'] / pdf_width * img_width),
#             int(bbox['top'] / pdf_height * img_height),
#             int(bbox['x1'] / pdf_width * img_width),
#             int(bbox['bottom'] / pdf_height * img_height),
#         ]

#     base_name = os.path.basename(pdf_path).split('.')[0]
#     output_path_base = os.path.join(output_image_dir, f"{base_name}_page_{page_number}")

#     # Full image with bounding boxes
#     if bbox_name:
#         draw.rectangle(scale_bbox(bbox_name), outline="red", width=3)
#     if bbox_addr:
#         draw.rectangle(scale_bbox(bbox_addr), outline="blue", width=3)
#     full_img_path = output_path_base + "_full.jpg"
#     image.save(full_img_path)

#     # Cropped images
#     title_crop_path = None
#     address_crop_path = None

#     if bbox_name:
#         title_crop = image.crop(scale_bbox(bbox_name))
#         title_crop_path = output_path_base + "_title.jpg"
#         title_crop.save(title_crop_path)

#     if bbox_addr:
#         address_crop = image.crop(scale_bbox(bbox_addr))
#         address_crop_path = output_path_base + "_address.jpg"
#         address_crop.save(address_crop_path)

#     return {
#         "full_image": full_img_path,
#         "title_image": title_crop_path,
#         "address_image": address_crop_path
#     }


# # === Test CLI ===
# if __name__ == "__main__":
#     import sys
#     path = sys.argv[1] if len(sys.argv) > 1 else "/home/robince/rfq_ingestion/project_title_and_address_extraction/src/tmp/sample.pdf"
#     out = extract_and_save_image(
#         pdf_path=path,
#         project_name="RFQ",
#         project_address="Publishing",
#         page_number=0  # Replace with actual page number from Gemini
#     )
#     print("Output paths:")
#     print(out)

import os
import numpy as np
from PIL import Image, ImageDraw
from pdf2image import convert_from_path
from rapidfuzz import fuzz
import pdfplumber
import time
import requests

from src.core.pdf_parsing_pdfplumber import extract_text_from_pdf, rotate_pdf_90_degrees

def normalize(s):
    return ''.join(c.lower() for c in str(s) if c.isalnum() or c.isspace()).strip()

def word_center(w):
    return (w['left'] + w['width'] / 2, w['top'] + w['height'] / 2)

def distance(p1, p2):
    return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5

def remove_outlier_words(word_list):
    if len(word_list) <= 2:
        return word_list
    centers = [word_center(w) for w in word_list]
    dists = [np.mean([distance(c1, c2) for j, c2 in enumerate(centers) if i != j]) for i, c1 in enumerate(centers)]
    if len(dists) < 4:
        return word_list
    q1, q3 = np.percentile(dists, [25, 75])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return [w for w, d in zip(word_list, dists) if lower <= d <= upper] or word_list

def _compute_bbox(words):
    if not words:
        return None
    for w in words:
        if not all(k in w for k in ['left', 'top', 'width', 'height']):
            raise ValueError(f"Malformed word box: {w}")
    return {
        'x0': min(w['left'] for w in words),
        'x1': max(w['left'] + w['width'] for w in words),
        'top': min(w['top'] for w in words),
        'bottom': max(w['top'] + w['height'] for w in words),
    }

def find_bounding_box(words, target_phrase):
    phrase_tokens = normalize(target_phrase).split()
    phrase_norm = " ".join(phrase_tokens)
    n = len(phrase_tokens)
    word_texts = [normalize(w['text']) for w in words]

    for i in range(len(word_texts) - n + 1):
        if word_texts[i:i + n] == phrase_tokens:
            return _compute_bbox(remove_outlier_words(words[i:i + n]))

    best_score = 0
    best_match = None
    for i in range(len(words)):
        for j in range(i + 1, min(i + n + 3, len(words) + 1)):
            window_words = words[i:j]
            window_text = " ".join(normalize(w['text']) for w in window_words)
            score = fuzz.token_sort_ratio(window_text, phrase_norm)
            if score > best_score:
                best_score = score
                best_match = window_words

    if best_score >= 80 and best_match:
        return _compute_bbox(remove_outlier_words(best_match))

    return None

def crop_fallback(image, location_type, pdf_width, pdf_height, img_width, img_height):
    if location_type == 'top':
        x0, y0 = 0, 0
        x1, y1 = img_width, int(0.75 * img_height)
    elif location_type == '':
        x0, y0 = 0, int(0.75 * img_height)
        x1, y1 = img_width, img_height
    elif location_type == 'left':
        x0, y0 = 0, 0
        x1, y1 = int(0.25 * img_width), img_height
    elif location_type == 'right':
        x0, y0 = int(0.75 * img_width), 0
        x1, y1 = img_width, img_height
    else:
        x0, y0 = 0, 0
        x1, y1 = img_width, img_height
    return image.crop((x0, y0, x1, y1))

def upload_to_signed_url(image_path, signed_url):
    try:
        with open(image_path, 'rb') as f:
            response = requests.put(signed_url, data=f, headers={'Content-Type': 'image/jpeg'})
            return response.status_code == 200
    except Exception:
        return False
    
def apply_scaled_crop_and_draw(image, bbox, pdf_width, pdf_height, img_width, img_height,
                                scale_factor=1.2, crop_height_factor=2.0, crop_width_factor=1.5):
    x0 = int(bbox['x0'] / pdf_width * img_width)
    y0 = int(bbox['top'] / pdf_height * img_height)
    x1 = int(bbox['x1'] / pdf_width * img_width)
    y1 = int(bbox['bottom'] / pdf_height * img_height)

    bbox_width = x1 - x0
    bbox_height = y1 - y0
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

    crop_half_width = int(crop_width_factor * bbox_width // 2)
    crop_half_height = int(crop_height_factor * bbox_height // 2)

    crop_x0 = max(0, cx - crop_half_width)
    crop_x1 = min(img_width, cx + crop_half_width)
    crop_y0 = max(0, cy - crop_half_height)
    crop_y1 = min(img_height, cy + crop_half_height)

    cropped_img = image.crop((crop_x0, crop_y0, crop_x1, crop_y1))

    draw = ImageDraw.Draw(cropped_img)
    rel_x0 = max(0, int((x0 - crop_x0) - (scale_factor - 1) / 2 * bbox_width))
    rel_y0 = max(0, int((y0 - crop_y0) - (scale_factor - 1) / 2 * bbox_height))
    rel_x1 = min(crop_x1 - crop_x0, int((x1 - crop_x0) + (scale_factor - 1) / 2 * bbox_width))
    rel_y1 = min(crop_y1 - crop_y0, int((y1 - crop_y0) + (scale_factor - 1) / 2 * bbox_height))

    draw.rectangle((rel_x0, rel_y0, rel_x1, rel_y1), outline="red", width=3)
    return cropped_img

def extract_and_save_image(
    pdf_path,
    project_name,
    project_address,
    page_number,
    location="",
    dpi=300,
    output_image_dir="./h2_images",
    name_image_signed_s3_url=None,
    address_image_signed_s3_url=None,
    words_normal=None,
    words_rotated=None,
    rotated_pdf_path=None,
    preloaded_image=None
):
    os.makedirs(output_image_dir, exist_ok=True)

    if words_normal is None or words_rotated is None or rotated_pdf_path is None:
        from src.core.pdf_parsing_pdfplumber import extract_text_from_pdf, rotate_pdf_90_degrees
        text_normal, words_normal, _ = extract_text_from_pdf(pdf_path, page_number)
        rotated_pdf_path = rotate_pdf_90_degrees(pdf_path)
        text_rotated, words_rotated, _ = extract_text_from_pdf(rotated_pdf_path, page_number)

    bbox_name = find_bounding_box(words_normal, project_name)
    bbox_addr = find_bounding_box(words_normal, project_address)
    used_rotated = False

    if not bbox_name and not bbox_addr:
        bbox_name = find_bounding_box(words_rotated, project_name)
        bbox_addr = find_bounding_box(words_rotated, project_address)
        used_rotated = True

    if preloaded_image is not None:
        original_image = preloaded_image.copy()
    else:
        from pdf2image import convert_from_path
        pil_image = convert_from_path(
            rotated_pdf_path if used_rotated else pdf_path,
            dpi=dpi,
            first_page=page_number + 1,
            last_page=page_number + 1
        )[0]
        original_image = pil_image.copy()

    import pdfplumber
    with pdfplumber.open(rotated_pdf_path if used_rotated else pdf_path) as pdf:
        if page_number >= len(pdf.pages):
            return {
                "full_image": "",
                "title_image": name_image_signed_s3_url,
                "address_image": address_image_signed_s3_url,
                "err_msg_title": "page not found",
                "err_msg_address": "page not found"
            }
        page = pdf.pages[page_number]
        pdf_width, pdf_height = page.width, page.height

    img_width, img_height = original_image.size
    base_name = os.path.splitext(os.path.basename(pdf_path))[0]
    output_path_base = os.path.join(output_image_dir, base_name)
    full_img_path = output_path_base + "_full.jpg"
    title_crop_path = ""
    address_crop_path = ""
    err_msg_title = ""
    err_msg_address = ""

    original_image.save(full_img_path, optimize=True)

    fallback_crop = None
    if bbox_name:
        title_crop = apply_scaled_crop_and_draw(original_image, bbox_name, pdf_width, pdf_height, img_width, img_height)
        title_crop_path = output_path_base + "_title.jpg"
        title_crop.save(title_crop_path, optimize=True)
    elif project_name.strip():
        fallback_crop = crop_fallback(original_image, location, pdf_width, pdf_height, img_width, img_height)
        title_crop_path = output_path_base + "_title.jpg"
        fallback_crop.save(title_crop_path, optimize=True)
    else:
        err_msg_title = "bounding box not found"

    if bbox_addr:
        address_crop = apply_scaled_crop_and_draw(original_image, bbox_addr, pdf_width, pdf_height, img_width, img_height)
        address_crop_path = output_path_base + "_address.jpg"
        address_crop.save(address_crop_path, optimize=True)
    elif project_address.strip():
        if fallback_crop is None:
            fallback_crop = crop_fallback(original_image, location, pdf_width, pdf_height, img_width, img_height)
        address_crop_path = output_path_base + "_address.jpg"
        fallback_crop.save(address_crop_path, optimize=True)
    else:
        err_msg_address = "bounding box not found"

    if title_crop_path and name_image_signed_s3_url:
        upload_to_signed_url(title_crop_path, name_image_signed_s3_url)

    if address_crop_path and address_image_signed_s3_url:
        upload_to_signed_url(address_crop_path, address_image_signed_s3_url)

    return {
        "full_image": full_img_path,
        "title_image": name_image_signed_s3_url,
        "address_image": address_image_signed_s3_url,
        "err_msg_title": err_msg_title,
        "err_msg_address": err_msg_address
    }


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "./src/tmp/sample.pdf"
    out = extract_and_save_image(
        pdf_path=path,
        project_name="RFQ",
        project_address="Publishing",
        page_number=0,
        location="bottom right"
    )
    print("Output paths:")
    print(out)



