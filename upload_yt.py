#!/usr/bin/env python3
"""
upload_yt.py
Uploads a video file to YouTube using OAuth credentials.
Called by encode_upload.yml GitHub Action.

Usage:
  python upload_yt.py \
    --file output.mp4 \
    --title "Python Automation Tip #47" \
    --description "Full description here" \
    --tags "python,automation,shorts"

Reads credentials from:
  client_secrets.json  (OAuth app credentials — from YT_CLIENT_SECRETS_JSON secret)
  token.json           (OAuth token — from YT_TOKEN_JSON secret)
"""

import argparse
import json
import os
import sys
import time

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]


def get_authenticated_service():
    """Load token.json and refresh if needed. Return authenticated YouTube service."""
    if not os.path.exists("token.json"):
        print("ERROR: token.json not found. Run first_auth.py locally first.")
        sys.exit(1)

    with open("token.json") as f:
        token_data = json.load(f)

    creds = Credentials(
        token=token_data.get("token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=token_data.get("client_id"),
        client_secret=token_data.get("client_secret"),
        scopes=SCOPES,
    )

    if creds.expired and creds.refresh_token:
        print("Token expired — refreshing...")
        creds.refresh(Request())
        print("Token refreshed successfully.")

    return build("youtube", "v3", credentials=creds)


def upload_video(youtube, file_path, title, description, tags):
    """Upload video to YouTube as a Short."""
    if not os.path.exists(file_path):
        print(f"ERROR: Video file not found: {file_path}")
        sys.exit(1)

    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    print(f"Uploading: {file_path} ({file_size_mb:.1f} MB)")

    # #Shorts in title and description ensures YouTube classifies it as a Short
    if "#Shorts" not in title:
        title = title + " #Shorts"
    if "#Shorts" not in description:
        description = description + "\n\n#Shorts #Python #Automation"

    tag_list = [t.strip() for t in tags.split(",")] if tags else []
    tag_list += ["Shorts", "Python", "automation", "programming"]

    body = {
        "snippet": {
            "title": title[:100],                  # YouTube max title = 100 chars
            "description": description[:5000],     # YouTube max description = 5000 chars
            "tags": tag_list[:500],                 # YouTube max 500 chars total tags
            "categoryId": "28",                    # 28 = Science & Technology
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": "public",             # public = visible immediately
            "selfDeclaredMadeForKids": False,
            "madeForKids": False,
        }
    }

    media = MediaFileUpload(
        file_path,
        mimetype="video/mp4",
        resumable=True,
        chunksize=1024 * 1024 * 5   # 5 MB chunks
    )

    request = youtube.videos().insert(
        part=",".join(body.keys()),
        body=body,
        media_body=media
    )

    response = None
    retry = 0
    max_retries = 5

    print("Starting upload...")
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                pct = int(status.progress() * 100)
                print(f"  Upload progress: {pct}%")
        except HttpError as e:
            if e.resp.status in [500, 502, 503, 504]:
                retry += 1
                if retry > max_retries:
                    print(f"ERROR: Upload failed after {max_retries} retries.")
                    sys.exit(1)
                wait = 2 ** retry
                print(f"  HTTP {e.resp.status} — retry {retry}/{max_retries} in {wait}s")
                time.sleep(wait)
            else:
                print(f"ERROR: HTTP {e.resp.status} — {e.content}")
                sys.exit(1)

    video_id = response["id"]
    print(f"Upload complete!")
    print(f"Video ID:  {video_id}")
    print(f"Video URL: https://www.youtube.com/shorts/{video_id}")
    return video_id


def main():
    parser = argparse.ArgumentParser(description="Upload a Short to YouTube")
    parser.add_argument("--file",        required=True, help="Path to video file")
    parser.add_argument("--title",       required=True, help="Video title")
    parser.add_argument("--description", default="",   help="Video description")
    parser.add_argument("--tags",        default="",   help="Comma-separated tags")
    args = parser.parse_args()

    youtube = get_authenticated_service()
    upload_video(youtube, args.file, args.title, args.description, args.tags)


if __name__ == "__main__":
    main()
