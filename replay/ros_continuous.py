#!/usr/bin/env python3
"""Continuous sensor replay experiment; predictions are retimestamped diagnostics, not live inference."""
import json,os,subprocess,sys,time
from pathlib import Path
import numpy as np,rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import PoseStamped,TransformStamped
from nav_msgs.msg import Odometry,Path as RosPath
from sensor_msgs.msg import CameraInfo,PointCloud2,PointField
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster,StaticTransformBroadcaster
sys.path.insert(0,'/workspace/mira_vln/scripts')
from region_gate import RegionGate
from projection import surface,decision
ROOT=Path('/workspace'); seq=sys.argv[1]; output_name=sys.argv[2] if len(sys.argv)>2 else seq; predictions=Path(sys.argv[3]) if len(sys.argv)>3 else ROOT/'ablation/results/replay-sequences-2b-int4.jsonl'; root=ROOT/'data/replay/pilot'; dest=ROOT/'data/replay/results'/output_name;dest.mkdir(parents=True,exist_ok=True)
manifest=Path(sys.argv[4]) if len(sys.argv)>4 else root/'manifest.jsonl';frame_dir=Path(sys.argv[5]) if len(sys.argv)>5 else root/'frames';rows=[r for r in map(json.loads,manifest.read_text().splitlines()) if r['environment']==seq]
preds={p['id']:p for p in map(json.loads,predictions.read_text().splitlines()) if p['type']=='prediction'}
log=open(dest/'planner.log','w')
debug_paths_enabled=os.environ.get('REPLAY_DEBUG_PATH')=='1'
planner_command=['ros2','launch','mira_vln','lidar_planner.launch.py']
if debug_paths_enabled:
 planner_command=['ros2','run','mira_vln_ego','lidar_planner','--ros-args','-r','cloud:=/cloud_registered','-r','odom:=/lio/odometry','--params-file','/workspace/mira_vln/config/lidar_planner.yaml','-p','publish_debug_path:=true']
planner=subprocess.Popen(planner_command,stdout=log,stderr=subprocess.STDOUT)
rclpy.init();gate=RegionGate();node=Node('tartanair_replay');cam_pub=node.create_publisher(CameraInfo,'/front_camera/rect/camera_info',qos_profile_sensor_data);cloud_pub=node.create_publisher(PointCloud2,'/cloud_registered',qos_profile_sensor_data);odom_pub=node.create_publisher(Odometry,'/lio/odometry',qos_profile_sensor_data);pred_pub=node.create_publisher(String,'/region_inference/result',10)
tf=TransformBroadcaster(node);static=StaticTransformBroadcaster(node);events=[];goals=[];commands=[];paths=[]
node.create_subscription(String,'/region_gate/status',lambda x:events.append(('gate',x.data)),10)
node.create_subscription(String,'/vln/goal_status',lambda x:events.append(('planner',x.data)),10)
node.create_subscription(PoseStamped,'/vln/goal',lambda x:goals.append([x.pose.position.x,x.pose.position.y,x.pose.position.z]),10)
node.create_subscription(RosPath,'/vln/debug_path',lambda x:paths.append([[p.pose.position.x,p.pose.position.y,p.pose.position.z] for p in x.poses]),10)
try:
 from quadrotor_msgs.msg import PositionCommand
 node.create_subscription(PositionCommand,'/vln/pos_cmd',lambda x:commands.append([x.position.x,x.position.y,x.position.z]),10)
except ImportError: pass
keepalive_state={}
def refresh_sensor_state():
    if not keepalive_state: return
    current=node.get_clock().now().to_msg()
    cloud=keepalive_state['cloud'];odom=keepalive_state['odom'];tfs=keepalive_state['tfs']
    cloud.header.stamp=current;odom.header.stamp=current
    for transform in tfs: transform.header.stamp=current
    tf.sendTransform(tfs);cloud_pub.publish(cloud);odom_pub.publish(odom)
if os.environ.get('REPLAY_SENSOR_HOLD')=='1':node.create_timer(.10,refresh_sensor_state)
mount=TransformStamped();mount.header.frame_id='base_link';mount.child_frame_id='lidar_link';mount.transform.rotation.w=1.;mount.header.stamp=node.get_clock().now().to_msg();static.sendTransform(mount)
def spin(seconds):
 end=time.monotonic()+seconds
 while time.monotonic()<end:rclpy.spin_once(node,timeout_sec=.005);rclpy.spin_once(gate,timeout_sec=.005)
def send_frame(row,pred):
 data=np.load(frame_dir/(row['id']+'.npz'));pos=data['position'];cloud=data['cloud'];qs=(data['camera_q'],data['body_q']); stamp=node.get_clock().now().to_msg();tfmsgs=[]
 for name,q in zip(('front_camera_optical_frame','base_link'),qs):
  t=TransformStamped();t.header.frame_id='odom';t.child_frame_id=name;t.header.stamp=stamp;t.transform.translation.x=float(pos[0]);t.transform.translation.y=float(pos[1]);t.transform.translation.z=float(pos[2]);t.transform.rotation.x=float(q[0]);t.transform.rotation.y=float(q[1]);t.transform.rotation.z=float(q[2]);t.transform.rotation.w=float(q[3]);tfmsgs.append(t)
 tf.sendTransform(tfmsgs)
 camera=CameraInfo();camera.header.stamp=stamp;camera.header.frame_id='front_camera_optical_frame';camera.width=640;camera.height=640;camera.k=[320.,0.,320.,0.,320.,320.,0.,0.,1.];cam_pub.publish(camera)
 msg=PointCloud2();msg.header.stamp=stamp;msg.header.frame_id='odom';msg.height=1;msg.width=len(cloud);msg.is_bigendian=False;msg.is_dense=True;msg.point_step=12;msg.row_step=12*len(cloud);msg.fields=[PointField(name=n,offset=i*4,datatype=PointField.FLOAT32,count=1) for i,n in enumerate(('x','y','z'))];msg.data=cloud.astype('<f4').tobytes();cloud_pub.publish(msg)
 odom=Odometry();odom.header.stamp=stamp;odom.header.frame_id='odom';odom.child_frame_id='base_link';odom.pose.pose.position.x=float(pos[0]);odom.pose.pose.position.y=float(pos[1]);odom.pose.pose.position.z=float(pos[2]);q=qs[1];odom.pose.pose.orientation.x=float(q[0]);odom.pose.pose.orientation.y=float(q[1]);odom.pose.pose.orientation.z=float(q[2]);odom.pose.pose.orientation.w=float(q[3]);odom_pub.publish(odom)
 if os.environ.get('REPLAY_SENSOR_HOLD')=='1':keepalive_state.update(cloud=msg,odom=odom,tfs=tfmsgs)
 spin(.005)
 if pred is None: return data,stamp
 payload={'text':pred['text'],'prompt_mode':'region','stamp_sec':stamp.sec,'stamp_nanosec':stamp.nanosec,'frame_id':'front_camera_optical_frame','image_width':640,'image_height':640};pred_pub.publish(String(data=json.dumps(payload)))
 return data,stamp
try:
 spin(2.5);records=[]
 for row in rows:
  pred=preds.get(row['id']);e0=len(events);g0=len(goals);c0=len(commands);p0=len(paths);start=time.monotonic();data,stamp=send_frame(row,pred);spin(max(0.,.1-(time.monotonic()-start)))
  choice=decision(json.dumps({'text':pred['text'] if pred else '','prompt_mode':'region','stamp_sec':stamp.sec,'stamp_nanosec':stamp.nanosec,'frame_id':'front_camera_optical_frame','image_width':640,'image_height':640}),.5)
  cell=choice[-1] if choice else None;mask=data['mask']; coverage=None;point=None;hit=None
  if cell is not None:
   rr,cc=divmod(cell,3);maskcell=mask[rr*640//3:(rr+1)*640//3,cc*640//3:(cc+1)*640//3];coverage=float(maskcell.sum()/mask.sum()) if mask.sum() else None
   point=surface(data['cloud'].astype(float),data['position'],data['camera_R'],[320,0,320,0,320,320,0,0,1],640,640,cell,.25,4.,5)
   if point is not None:
    opt=(point-data['position'])@data['camera_R'];u=int(round(320+320*opt[0]/opt[2]));v=int(round(320+320*opt[1]/opt[2]));hit=bool(mask[v,u]) if 0<=u<640 and 0<=v<640 else None
  record={'id':row['id'],'target':row['target'],'frame':row['frame'],'image':row['image'],'text':pred['text'] if pred else None,'answer':pred['answer'] if pred else None,'inference_seconds':pred['total_seconds'] if pred else None,'freshness_real':pred.get('passes_age_lower_bound',pred.get('under_3s',False)) if pred else None,'timestamp_mode':'retimestamped prerecorded answer: diagnostic only','sensor_mode':'consecutive frames, target 10 Hz open-loop', 'frame_start_monotonic_s':start, 'processing_interval_s':time.monotonic()-start,'camera_position':data['position'].tolist(),'camera_rotation':data['camera_R'].tolist(),'selected_surface_world':point.tolist() if point is not None else None,'surface_hits_target_class':hit,'target_mask_fraction_in_cell':coverage,'events':events[e0:],'goals':goals[g0:],'commands':commands[c0:],'debug_paths':paths[p0:]};records.append(record)
  print(json.dumps(record),flush=True)
 (dest/'ros-results.json').write_text(json.dumps(records,indent=2)+'\n')
finally:
 node.destroy_node();gate.destroy_node();rclpy.shutdown();planner.terminate()
 try: planner.wait(timeout=5)
 except subprocess.TimeoutExpired: planner.kill();planner.wait()
 log.close()
