import os
import json
import logging
import time
from collections import deque

from DataStructure.goal import init_goal_seq
from DataStructure.constraints import Constraints
from DataStructure.action import GUIAction

from Perception.device import AndroidDevice
from Perception.parse_tree import parse_and_prune_xml

from LLMService.client_factory import LLMService

from goal_gen_test.test_gpt import goal_gen
from constraints_gen_test.test_gpt import constraints_gen
from action_gen_test.test_gpt import action_gen

from oracle.oracle import Oracle
def APP(task=""):
    
    llm=LLMService()
    d=AndroidDevice()
    data_path=os.path.join(os.getcwd(),"test_data")
    logging.info(f"Starting APP execution. Task: {task}")
    
    

    index=0
    init_shot_path=os.path.join(data_path,f"{index}.png")
    logging.info(f"Taking initial snapshot at {init_shot_path}")
    d.snapshot(init_shot_path)

    #初始化子目标序列
    logging.info("Generating initial goal sequence...")
    goal_seq:init_goal_seq=goal_gen(task,llm,init_shot_path)
    logging.info(f"Initial goal sequence generated: {len(goal_seq.sub_goal_roadmap)} steps.")

    if not os.path.exists(data_path):
        os.makedirs(data_path)
    with open(os.path.join(data_path,"goal_seq.json"),"w",encoding="utf-8") as f:
        f.write(goal_seq.model_dump_json(indent=2))
    
    goals = deque(goal_seq.sub_goal_roadmap)

    
    while goals:
        cur_goal=goals.popleft()
        logging.info(f"Processing goal {index + 1}: {cur_goal}")

        if index ==0:
            shot_path=init_shot_path
        else:
            shot_path=os.path.join(data_path,f"{index+1}.png")
            logging.info(f"Taking snapshot for step {index+1} at {shot_path}")
            d.snapshot(shot_path)
        
        logging.info("Generating constraints for current goal...")
        constraints_result = constraints_gen(task,llm,cur_goal,shot_path)
        logging.info(f"Constraints generated for goal {index}.")

        with open(os.path.join(data_path,f"constraints_{index+1}.json"),"w",encoding="utf-8") as f:
            f.write(constraints_result.model_dump_json(indent=2))

        logging.info(f"Achieving goal {index+1}")
        excetute_goal(task,goals,d,llm,cur_goal,constraints_result,index+1,data_path)
        index+=1
    
    logging.info("APP execution completed.")

def excetute_goal(task,goals,d,llm,cur_goal,constraints,index,data_path):
    action_history=[]
    step=0

    dump_tree=d.dump_hierarchy()
    dump_path=os.path.join(data_path,f"dump_{index}_{step}.json")
    logging.info(f"Taking dump for step {index}_{step} at {dump_path}")
    simple_dump_tree=parse_and_prune_xml(dump_tree, dump_path=dump_path)
    shot_path=os.path.join(data_path,f"{index}_{step}.png")
    logging.info(f"Taking snapshot for step {index}_{step} at {shot_path}")
    d.snapshot(shot_path)

    oracle=Oracle(task,constraints.constraints,goals,llm,d,cur_goal)
    while True:
        
        logging.info("Generating action for current goal...")
        action=action_gen(task,cur_goal,d,llm,action_history,simple_dump_tree,shot_path)
        action_history.append(action)
        action_path=os.path.join(data_path,f"action_{index}_{step}.json")
        logging.info(f"Saving action for step {index}_{step} at {action_path}")
        with open(action_path,"w",encoding="utf-8") as f:
            json.dump([a.model_dump() for a in action_history], f, indent=2, ensure_ascii=False)
        d.execute(action)

        #等待执行完毕
        time.sleep(3)

        step+=1
        dump_tree=d.dump_hierarchy()
        dump_path=os.path.join(data_path,f"dump_{index}_{step}.json")
        logging.info(f"Taking dump for step {index}_{step} at {dump_path}")
        simple_dump_tree=parse_and_prune_xml(dump_tree, dump_path=dump_path)
        shot_path=os.path.join(data_path,f"{index}_{step}.png")
        logging.info(f"Taking snapshot for step {index}_{step} at {shot_path}")
        d.snapshot(shot_path)

        replan_path=os.path.join(data_path,f"replan_{index}.json")
        oracle_path=os.path.join(data_path,f"oracle_{index}_{step}.json")
        oracle_result=oracle.check(action_history,action,simple_dump_tree,shot_path,replan_path,oracle_path)


        if oracle_result=="REPLAN":
            logging.warning("Oracle replanned. excute new goal...")
            break
        elif oracle_result=="SUCCESS":
            logging.info("Oracle marked as success. Moving to next goal.")
            break
        elif oracle_result=="ERROR":
            logging.error("Oracle returned error. Stopping.")
            break
        elif oracle_result=="CONTINUE":
            logging.info("Oracle returned continue. Continuing to next step.")
            continue


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    APP("Send a meesage to 221240051@smail.nju.edu.cn to notify there is a meeting at 2026-01-27 14:00 using Gmail")