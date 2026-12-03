#!/usr/bin/env python3
"""Isolated MuJoCo + ROS gate/planner diagnostic with synthetic grid responses.

The physical plant uses a simplified force-controlled sphere, not a quadrotor.
The perception response is scripted, not an actual VLM prediction. No hardware.
"""
import json
import os
import math
import subprocess
import sys
import time
from pathlib import Path

import mujoco
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry, Path as RosPath
from quadrotor_msgs.msg import PositionCommand
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import String

ROOT=Path('/workspace');sys.path.insert(0,str(ROOT/'simulation/isaac'));sys.path.insert(0,str(ROOT/'mira_vln/scripts'))
from ros_bridge import SimulatorBridge
import region_gate
from region_gate import RegionGate

ASSET_DIR=os.environ.get('VLN_TEST_ASSET_DIR','living-reconstruction')
FRAMES=[int(x) for x in os.environ.get('VLN_RECONSTRUCTION_FRAMES','20,25,30,35,40').split(',')]
ASSETS=''.join(f'<mesh name="m{i}" file="mesh-{i:03d}.obj"/><texture name="t{i}" type="2d" file="texture-{i:03d}.png"/><material name="a{i}" texture="t{i}" emission="0.8" specular="0" shininess="0"/>' for i in FRAMES)
SCENE=''.join(f'<geom name="house{i}" type="mesh" mesh="m{i}" material="a{i}" contype="0" conaffinity="0"/>' for i in FRAMES)
XML=f'''<mujoco model="reconstructed_living_room"><compiler meshdir="/workspace/data/mujoco/{ASSET_DIR}" texturedir="/workspace/data/mujoco/{ASSET_DIR}"/><option timestep="0.01" gravity="0 0 -9.81"/><visual><global offwidth="480" offheight="480"/></visual><asset>{ASSETS}</asset><worldbody><light pos="0 0 3" dir="0 1 -0.5" ambient=".7 .7 .7" diffuse=".4 .4 .4"/>{SCENE}
<body name="drone" pos="0 0 1.2" quat=".7071067812 0 0 .7071067812"><freejoint name="vehicle"/><inertial pos="0 0 0" mass="1" diaginertia=".03 .03 .03"/><geom name="body" type="sphere" size=".12" rgba=".1 .3 .8 1"/><camera name="front" pos="0 0 0" xyaxes="0 -1 0 0 0 1" fovy="90"/></body></worldbody></mujoco>'''


def main():
    region=os.environ.get('VLN_TEST_REGION','MIDDLE-LEFT'); run_name=os.environ.get('VLN_TEST_NAME','living-pipeline');output=ROOT/'data/mujoco'/run_name;output.mkdir(parents=True,exist_ok=True)
    model=mujoco.MjModel.from_xml_string(XML);data=mujoco.MjData(model);mujoco.mj_forward(model,data)
    renderer=mujoco.Renderer(model,height=480,width=480)
    log=open(output/'planner.log','w');planner=subprocess.Popen(['ros2','run','mira_vln_ego','lidar_planner','--ros-args','-r','cloud:=/cloud_registered','-r','odom:=/lio/odometry','--params-file','/workspace/mira_vln/config/lidar_planner.yaml','-p','publish_debug_path:=true'],stdout=log,stderr=subprocess.STDOUT)
    rclpy.init();bridge=SimulatorBridge();gate=RegionGate();node=Node('mujoco_pipeline_diagnostic')
    rgbpub=node.create_publisher(Image,'/sim/camera/rgb',qos_profile_sensor_data);depthpub=node.create_publisher(Image,'/sim/camera/depth',qos_profile_sensor_data);infopub=node.create_publisher(CameraInfo,'/sim/camera/info',qos_profile_sensor_data);odompub=node.create_publisher(Odometry,'/sim/odometry',qos_profile_sensor_data);predpub=node.create_publisher(String,'/region_inference/result',10)
    state={'command':None,'events':[],'paths':[],'goals':[],'trace':[],'frames':0,'contacts':0,'selected_surfaces':[],'frame_poses':[]}
    original_surface=region_gate.surface
    def logged_surface(*args, **kwargs):
        point=original_surface(*args, **kwargs)
        if point is not None: state['selected_surfaces'].append(point.tolist())
        return point
    region_gate.surface=logged_surface
    def command(msg):state['command']={'position':[msg.position.x,msg.position.y,msg.position.z],'velocity':[msg.velocity.x,msg.velocity.y,msg.velocity.z]}
    node.create_subscription(PositionCommand,'/sim/vln/position_command',command,10)
    node.create_subscription(String,'/vln/goal_status',lambda x:state['events'].append({'time_s':time.monotonic()-start,'status':x.data}),10)
    node.create_subscription(String,'/region_gate/status',lambda x:state['events'].append({'time_s':time.monotonic()-start,'gate':x.data}),10)
    node.create_subscription(PoseStamped,'/vln/goal',lambda x:state['goals'].append([x.pose.position.x,x.pose.position.y,x.pose.position.z]),10)
    node.create_subscription(RosPath,'/vln/debug_path',lambda x:state['paths'].append([[p.pose.position.x,p.pose.position.y,p.pose.position.z] for p in x.poses]),10)
    focal=480/(2*math.tan(math.radians(90)/2));body=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_BODY,'drone')
    start=time.monotonic();last=start;last_sensor=start;last_trace=start;answer_count=0;initial=data.qpos[:3].copy();pending=[]
    try:
        while time.monotonic()-start<float(os.environ.get('VLN_TEST_DURATION_S','30')):
            now=time.monotonic()
            for _ in range(8):
                for n in (node,bridge,gate):rclpy.spin_once(n,timeout_sec=0)
            dt=now-last
            if dt>=.01:
                cmd=state['command'];target=np.array(cmd['position']) if cmd else initial;desired_v=np.array(cmd['velocity']) if cmd else np.zeros(3)
                accel=3*(target-data.qpos[:3])+2*(desired_v-data.qvel[:3]);accel=np.clip(accel,-1.0,1.0)
                data.xfrc_applied[body,:3]=accel+[0,0,9.81];data.xfrc_applied[body,3:]=0
                # Optional experimental controller: rotate toward the fixed accepted
                # goal while translating. This is not the repository planner's yaw.
                if os.environ.get('VLN_SIM_FACE_GOAL')=='1' and state['goals'] and cmd:
                    direction=np.array(state['goals'][0][:2])-data.qpos[:2]
                    if np.linalg.norm(direction)>.3:
                        desired_yaw=math.atan2(direction[1],direction[0]);q=data.qpos[3:7]
                        yaw=math.atan2(2*(q[0]*q[3]+q[1]*q[2]),1-2*(q[2]*q[2]+q[3]*q[3]))
                        err=math.atan2(math.sin(desired_yaw-yaw),math.cos(desired_yaw-yaw))
                        data.xfrc_applied[body,5]=np.clip(.18*err-.09*data.qvel[5],-.12,.12)
                steps=min(int(dt/.01),20)
                for _ in range(steps):mujoco.mj_step(model,data)
                last=now
                state['contacts']+=sum(1 for i in range(data.ncon) if data.contact[i].geom1==mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,'body') or data.contact[i].geom2==mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,'body'))
            if now-last_sensor>=.1:
                renderer.disable_depth_rendering();renderer.update_scene(data,camera='front');rgb=np.ascontiguousarray(renderer.render())
                renderer.enable_depth_rendering();renderer.update_scene(data,camera='front');depth=np.ascontiguousarray(renderer.render(),dtype='<f4')
                stamp=node.get_clock().now().to_msg();im=Image();im.header.stamp=stamp;im.width=480;im.height=480;im.encoding='rgb8';im.step=480*3;im.data=rgb.tobytes()
                dep=Image();dep.header.stamp=stamp;dep.width=480;dep.height=480;dep.encoding='32FC1';dep.step=480*4;dep.data=depth.tobytes()
                info=CameraInfo();info.header.stamp=stamp;info.width=480;info.height=480;info.k=[focal,0.,240.,0.,focal,240.,0.,0.,1.]
                odom=Odometry();odom.header.stamp=stamp;odom.header.frame_id='odom';odom.child_frame_id='base_link';p=data.qpos[:3];q=data.qpos[3:7];odom.pose.pose.position.x,odom.pose.pose.position.y,odom.pose.pose.position.z=map(float,p);odom.pose.pose.orientation.w,odom.pose.pose.orientation.x,odom.pose.pose.orientation.y,odom.pose.pose.orientation.z=map(float,q)
                rot=np.empty(9);mujoco.mju_quat2Mat(rot,q);bodyvel=rot.reshape(3,3).T@data.qvel[:3];odom.twist.twist.linear.x,odom.twist.twist.linear.y,odom.twist.twist.linear.z=map(float,bodyvel)
                for pub,msg in [(rgbpub,im),(depthpub,dep),(infopub,info),(odompub,odom)]:pub.publish(msg)
                if now-start>3 and answer_count<3:pending.append((stamp,now));answer_count+=1
                from PIL import Image as PILImage
                PILImage.fromarray(rgb).save(output/f'frame-{state["frames"]:04d}.png');state['frame_poses'].append({'time_s':time.monotonic()-start,'position':data.qpos[:3].tolist(),'quaternion_wxyz':data.qpos[3:7].tolist()});state['frames']+=1;last_sensor=now
            if pending and now-pending[0][1]>.08:
                stamp,_=pending.pop(0);payload={'text':json.dumps({'region':region,'confidence':0.95}),'prompt_mode':'region','stamp_sec':stamp.sec,'stamp_nanosec':stamp.nanosec,'frame_id':'front_camera_optical_frame','image_width':480,'image_height':480};predpub.publish(String(data=json.dumps(payload)))
            if now-last_trace>=.1:
                state['trace'].append({'time_s':now-start,'position':data.qpos[:3].tolist(),'velocity':data.qvel[:3].tolist(),'command':state['command']});last_trace=now
            if any(e.get('status')=='reached' or e.get('status','').startswith(('failed:','rejected:')) for e in state['events']):break
            time.sleep(.001)
        state['method']=f'MuJoCo multi-frame reconstructed living room, incomplete non-colliding scene, simplified force-driven sphere, real gate/planner, scripted {region} responses; no VLM';state['simulated_time_s']=float(data.time);state['experimental_yaw_controller']=os.environ.get('VLN_SIM_FACE_GOAL')=='1'
        (output/'result.json').write_text(json.dumps(state,indent=2)+'\n');print(json.dumps({k:state[k] for k in ('method','events','goals','frames','contacts','simulated_time_s')}),flush=True)
    finally:
        renderer.close();node.destroy_node();gate.destroy_node();bridge.destroy_node();rclpy.shutdown();planner.terminate()
        try:planner.wait(timeout=5)
        except subprocess.TimeoutExpired:planner.kill();planner.wait()
        log.close()

if __name__=='__main__':main()
