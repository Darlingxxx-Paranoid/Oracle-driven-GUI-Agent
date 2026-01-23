import os
import base64
import mimetypes

def encode_image_to_url(image_path: str) -> str:
    """
     读取本地图片并转换为标准 Data URI 格式
     格式示例: "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
     """
    with open(image_path, "rb") as image_file:
        base64_data = base64.b64encode(image_file.read()).decode('utf-8')
        return f"data:image/png;base64,{base64_data}"