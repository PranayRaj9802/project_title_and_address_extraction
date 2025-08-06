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
    rotated_pdf_path=None
):
    os.makedirs(output_image_dir, exist_ok=True)

    # Fallback if needed
    if words_normal is None or words_rotated is None or rotated_pdf_path is None:
        text_normal, words_normal, _ = extract_text_from_pdf(pdf_path, page_number)
        rotated_pdf_path = rotate_pdf_90_degrees(pdf_path)
        text_rotated, words_rotated, _ = extract_text_from_pdf(rotated_pdf_path, page_number)

    # Step 1: Find bounding boxes
    bbox_name = find_bounding_box(words_normal, project_name)
    bbox_addr = find_bounding_box(words_normal, project_address)
    used_rotated = False

    if not bbox_name and not bbox_addr:
        bbox_name = find_bounding_box(words_rotated, project_name)
        bbox_addr = find_bounding_box(words_rotated, project_address)
        used_rotated = True

    # Step 2: Convert PDF to image
    try:
        pil_image = convert_from_path(
            rotated_pdf_path if used_rotated else pdf_path,
            dpi=dpi,
            first_page=page_number + 1,
            last_page=page_number + 1
        )[0]
        original_image = pil_image.copy()
    except Exception:
        return {
            "full_image": "",
            "title_image": name_image_signed_s3_url,
            "address_image": address_image_signed_s3_url,
            "err_msg_title": "image conversion error",
            "err_msg_address": "image conversion error"
        }

    # Step 3: Get PDF dimensions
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
    base_name = os.path.basename(pdf_path).split('.')[0]
    output_path_base = os.path.join(output_image_dir, f"{base_name}")
    full_img_path = output_path_base + "_full.jpg"
    title_crop_path = ""
    address_crop_path = ""
    err_msg_title = ""
    err_msg_address = ""
    original_image.save(full_img_path)

    # Step 4: Process Title Image
    if bbox_name and bbox_addr:
        try:
            pil_image = convert_from_path(
                rotated_pdf_path if used_rotated else pdf_path,
                dpi=dpi,
                first_page=page_number + 1,
                last_page=page_number + 1
            )[0]
            original_image = pil_image.copy()
        except Exception:
            return {
                "full_image": "",
                "title_image": name_image_signed_s3_url,
                "address_image": address_image_signed_s3_url,
                "err_msg_title": "image conversion error",
                "err_msg_address": "image conversion error"
            }

        # Step 3: Get PDF dimensions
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
        title_crop = apply_scaled_crop_and_draw(
            original_image, bbox_name,
            pdf_width, pdf_height,
            img_width, img_height
        )
        address_crop = apply_scaled_crop_and_draw(
            original_image, bbox_addr,
            pdf_width, pdf_height,
            img_width, img_height
        )
        title_crop_path = output_path_base + "_title.jpg"
        title_crop.save(title_crop_path)
        address_crop_path = output_path_base + "_address.jpg"
        address_crop.save(address_crop_path)
    
    elif bbox_name and not bbox_addr:
        try:
            pil_image = convert_from_path(
                rotated_pdf_path if used_rotated else pdf_path,
                dpi=dpi,
                first_page=page_number + 1,
                last_page=page_number + 1
            )[0]
            original_image = pil_image.copy()
        except Exception:
            return {
                "full_image": "",
                "title_image": name_image_signed_s3_url,
                "address_image": address_image_signed_s3_url,
                "err_msg_title": "image conversion error",
                "err_msg_address": "image conversion error"
            }

        # Step 3: Get PDF dimensions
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
        title_crop = apply_scaled_crop_and_draw(
            original_image, bbox_name,
            pdf_width, pdf_height,
            img_width, img_height
        )
        title_crop_path = output_path_base + "_title.jpg"
        title_crop.save(title_crop_path)
    
    elif project_name.strip():
        print('fallback_crop_applied', location)
        if used_rotated:
            fallback_crop = crop_fallback(original_image.rotate(90, expand = True), location, pdf_width, pdf_height, img_width = img_height, img_height = img_width)
        else:
            fallback_crop = crop_fallback(original_image, location, pdf_width, pdf_height, img_width = img_height, img_height = img_width)
        title_crop_path = output_path_base + "_title.jpg"
        fallback_crop.save(title_crop_path)
    else:
        err_msg_title = "bounding box not found"

    # Step 5: Process Address Image
    if bbox_addr:
        address_crop = apply_scaled_crop_and_draw(
            original_image, bbox_addr,
            pdf_width, pdf_height,
            img_width, img_height
        )
        address_crop_path = output_path_base + "_address.jpg"
        address_crop.save(address_crop_path)
    elif project_address.strip():
        if used_rotated:
            fallback_crop = crop_fallback(original_image.rotate(90, expand = True), location, pdf_width, pdf_height, img_width = img_height, img_height = img_width)
        else:
            fallback_crop = crop_fallback(original_image, location, pdf_width, pdf_height, img_width, img_height)
        address_crop_path = output_path_base + "_address.jpg"
        fallback_crop.save(address_crop_path)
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