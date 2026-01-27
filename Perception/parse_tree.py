import xml.etree.ElementTree as ET

import json
import os

def parse_and_prune_xml(xml_content, dump_path=None):
    """
    将原始 XML 转换为精简的、LLM 易读的格式。
    只保留：可点击、可输入、可滚动，或包含重要文本的节点。
    
    Args:
        xml_content (str): XML content string.
        dump_path (str, optional): Path to save the pruned JSON output.
    """
    try:
        root = ET.fromstring(xml_content)
    except ET.ParseError:
        return "Error: Invalid XML"

    elements_list = []
    
    # 递归遍历 (或者使用 root.iter() 深度优先遍历)
    for node in root.iter():
        # 获取属性
        attrib = node.attrib
        
        # 1. 过滤：判断是否是“关键元素”
        # 这里的逻辑可以根据你的业务微调
        is_clickable = attrib.get('clickable') == 'true'
        is_scrollable = attrib.get('scrollable') == 'true'
        is_editable = attrib.get('focusable') == 'true' # 往往意味着输入框
        text = attrib.get('text', '')
        desc = attrib.get('content-desc', '')
        
        # 核心逻辑：如果是纯布局节点，且没有文本描述，直接扔掉
        # 除非它是可点击的（比如一个图片按钮）
        if not (is_clickable or is_scrollable or is_editable or text or desc):
            continue
            
        # 2. 坐标转换：将 bounds string "[0,0][1080,2400]" 转为数字，方便 Agent 算中心点
        bounds = attrib.get('bounds', '[0,0][0,0]')
        # (这里可以加一个简单的正则解析 bounds，计算 center_x, center_y)
        
        # 3. 构建精简描述
        element_info = {
            "class": attrib.get('class', '').split('.')[-1], # 只保留类名最后一部分，如 TextView
            "text": text if text else None,
            "desc": desc if desc else None,
            "action": []
        }
        
        if is_clickable: element_info["action"].append("click")
        if is_scrollable: element_info["action"].append("scroll")
        if is_editable: element_info["action"].append("input")
        
        # 去除空值
        element_info = {k: v for k, v in element_info.items() if v}
        
        # 只有当元素真的包含信息时才添加
        if "text" in element_info or "desc" in element_info or "action" in element_info:
            # 可以在这里把 bounds 加回去，或者生成一个 ID 给 SoM (Set-of-Mark)
            element_info["bounds"] = bounds 
            elements_list.append(element_info)

    # Adding index to each element
    for idx, element in enumerate(elements_list):
        element["index"] = idx

    if dump_path:
        # Ensure directory exists
        folder = os.path.dirname(dump_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(dump_path, "w", encoding="utf-8") as f:
            json.dump(elements_list, f, indent=2, ensure_ascii=False)

    return elements_list
