import os
import time
import base64
import requests
from requests import HTTPError

# Configuration constants
MAX_ERR_MSG_LEN = 1024
MAX_DB_ALLOWED_ELAPSED_TIME = 99999.999
SLEEP_TIME = 1
PRODUCTION_PROXY_BASE = ""  # Set this if needed in production

def download_specsheet_from_url(specsheet_url: str, specsheet_local_filepath: str, retry: bool = True):
    print(f"[INFO] Downloading PDF from URL: {specsheet_url}")
    specsheet_url = specsheet_url.strip()
    start_time = time.time()

    deployment_environment = os.environ.get("DEPLOYMENT_ENV", "staging")

    if deployment_environment == "production":
        proxy_url = PRODUCTION_PROXY_BASE
    elif deployment_environment == "staging":
        proxy_url = "https://wvproxy.parspec.xyz/controller/rate_limited_download?url="
    else:
        raise ValueError("Invalid deployment environment")

    if not proxy_url:
        raise ValueError("Proxy URL not set in the environment variable")

    encoded_url = base64.urlsafe_b64encode(specsheet_url.encode()).decode()
    specsheet_proxy_url = proxy_url + encoded_url

    try:
        response = requests.get(specsheet_proxy_url)
        response_status_code = response.status_code
        response.raise_for_status()

        with open(specsheet_local_filepath, "wb") as f:
            f.write(response.content)

        flag_success_download = True
        err_msg = ""
    except HTTPError as http_err:
        print("[ERROR] HTTPError occurred during PDF download.")
        if response_status_code == 429 and retry:
            print(f"[INFO] Retry after sleeping for {SLEEP_TIME} seconds.")
            time.sleep(SLEEP_TIME)
            return download_specsheet_from_url(specsheet_url, specsheet_local_filepath, retry=False)
        err_msg = f"[HTTPError] {str(http_err)}"[:MAX_ERR_MSG_LEN]
        flag_success_download = False
    except Exception as e:
        print("[ERROR] General error during PDF download.")
        err_msg = f"[Exception] {str(e)}"[:MAX_ERR_MSG_LEN]
        flag_success_download = False

    end_time = time.time()
    download_elapsed_time = round(end_time - start_time, 2)
    download_elapsed_time = min(download_elapsed_time, MAX_DB_ALLOWED_ELAPSED_TIME)

    return flag_success_download, download_elapsed_time, err_msg


# Optional test block for standalone testing
if __name__ == "__main__":
    os.makedirs(os.path.join(os.path.dirname(__file__), "../tmp"), exist_ok=True)

    test_url = "https://nha.gov.in/img/resources/Model-RFQ-Field-Investigation-Final-Ver-approved-on-file.pdf"
    test_file_name = "sample.pdf"
    local_path = os.path.join(os.path.dirname(__file__), "../tmp", test_file_name)

    success, elapsed, error = download_specsheet_from_url(test_url, local_path)
    print("PDF saved to:", local_path)
    print(f"Success: {success}")
    print(f"Elapsed Time: {elapsed} seconds")
    print(f"Error: {error}")
