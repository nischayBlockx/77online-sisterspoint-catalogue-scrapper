"""Upload (create or overwrite by name) files to a Google Drive folder with a service account.

Env: GDRIVE_SA_JSON (service-account key JSON), GDRIVE_FOLDER_ID (folder inside a Shared Drive, or a
folder shared with the service account). Usage: python tools/upload_drive.py file:DriveName [file:DriveName ...]
"""
import json, os, sys
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
creds = service_account.Credentials.from_service_account_info(
    json.loads(os.environ["GDRIVE_SA_JSON"]), scopes=["https://www.googleapis.com/auth/drive"])
drive = build("drive", "v3", credentials=creds, cache_discovery=False)
folder = os.environ["GDRIVE_FOLDER_ID"]
for arg in sys.argv[1:]:
    path, name = arg.split(":", 1)
    media = MediaFileUpload(path, mimetype=XLSX, resumable=True)
    q = f"name = '{name}' and '{folder}' in parents and trashed = false"
    found = drive.files().list(q=q, fields="files(id)", supportsAllDrives=True,
                               includeItemsFromAllDrives=True).execute()["files"]
    if found:
        drive.files().update(fileId=found[0]["id"], media_body=media, supportsAllDrives=True).execute()
        print("updated", name)
    else:
        drive.files().create(body={"name": name, "parents": [folder]}, media_body=media,
                             supportsAllDrives=True).execute()
        print("created", name)
