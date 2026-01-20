import os
import base64
import mimetypes

def encode_image_to_url(image_path: str) -> str:
    """
     读取本地图片并转换为标准 Data URI 格式
     格式示例: "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
     """
    # 1. 猜测 MIME 类型 (如 image/png, image/jpeg)
    mime_type, _ = mimetypes.guess_type(image_path)
        
    # 兜底逻辑：如果识别失败，默认设为 jpeg 或 png
    if not mime_type:
        mime_type = "image/jpeg"

    # 2. 读取并编码
    with open(image_path, "rb") as image_file:
        encoded_bytes = base64.b64encode(image_file.read())
        encoded_string = encoded_bytes.decode('utf-8')
            
    # 3. 拼接前缀
    return {"url":f"data:{mime_type};base64,{encoded_string}"}