import os
import json
from Perception.device import AndroidDevice

action_path=os.path.join(os.getcwd(),"data\\action.json")
with open(action_path,"r",encoding="utf-8") as f:
    action=json.load(f)

device=AndroidDevice()
device.execute(action)