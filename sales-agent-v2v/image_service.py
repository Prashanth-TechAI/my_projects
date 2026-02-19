import os
import uuid
import io
import aiofiles
import requests
from fastapi import UploadFile
from PIL import Image
from config import settings
from typing import Optional
import validators


class ImageService:
    """Service for handling image uploads and storage"""
    
    def __init__(self):
        self.upload_dir = settings.UPLOAD_DIR
        self.max_file_size = settings.MAX_FILE_SIZE
        self._ensure_upload_dir()
    
    def _ensure_upload_dir(self):
        """Create upload directory if it doesn't exist"""
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(os.path.join(self.upload_dir, "items"), exist_ok=True)
    
    async def save_uploaded_file(self, file: UploadFile, user_id: int) -> tuple[str, str]:
        """Save uploaded file from camera/gallery"""
        try:
            # Validate file size
            file_content = await file.read()
            if len(file_content) > self.max_file_size:
                raise ValueError(f"File size exceeds {self.max_file_size} bytes")
            
            # Validate image
            image = Image.open(io.BytesIO(file_content))
            image.verify()
            
            # Generate unique filename
            file_extension = os.path.splitext(file.filename)[1] or ".jpg"
            filename = f"{uuid.uuid4()}{file_extension}"
            user_dir = os.path.join(self.upload_dir, "items", str(user_id))
            os.makedirs(user_dir, exist_ok=True)
            
            file_path = os.path.join(user_dir, filename)
            image_url = f"/uploads/items/{user_id}/{filename}"
            
            # Save file
            async with aiofiles.open(file_path, 'wb') as f:
                await f.write(file_content)
            
            return file_path, image_url
            
        except Exception as e:
            raise Exception(f"Error saving file: {str(e)}")
    
    async def download_from_url(self, url: str, user_id: int) -> tuple[str, str]:
        """Download image from URL"""
        try:
            # Validate URL
            if not validators.url(url):
                raise ValueError("Invalid URL")
            
            # Download image
            response = requests.get(url, timeout=10, stream=True)
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('content-type', '')
            if not content_type.startswith('image/'):
                raise ValueError("URL does not point to an image")
            
            # Read image data
            image_data = response.content
            
            if len(image_data) > self.max_file_size:
                raise ValueError(f"File size exceeds {self.max_file_size} bytes")
            
            # Validate image
            image = Image.open(io.BytesIO(image_data))
            image.verify()
            
            # Generate filename
            file_extension = os.path.splitext(url)[1] or ".jpg"
            if not file_extension.startswith('.'):
                file_extension = ".jpg"
            filename = f"{uuid.uuid4()}{file_extension}"
            user_dir = os.path.join(self.upload_dir, "items", str(user_id))
            os.makedirs(user_dir, exist_ok=True)
            
            file_path = os.path.join(user_dir, filename)
            image_url = f"/uploads/items/{user_id}/{filename}"
            
            # Save file
            async with aiofiles.open(file_path, 'wb') as f:
                await f.write(image_data)
            
            return file_path, image_url
            
        except Exception as e:
            raise Exception(f"Error downloading from URL: {str(e)}")

