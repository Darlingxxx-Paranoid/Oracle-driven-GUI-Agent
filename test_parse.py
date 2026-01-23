import os
import json
from Perception.parse_tree import parse_and_prune_xml

xml_path=os.path.join(os.getcwd(),"data\\2.xml")
with open(xml_path,"r",encoding="utf-8") as f:
    xml_content=f.read()

xml_content_parsed=parse_and_prune_xml(xml_content)

xml_parsed_path=os.path.join(os.getcwd(),"data\\2.json")
with open(xml_parsed_path,"w",encoding="utf-8") as f:
    f.write(json.dumps(xml_content_parsed))   