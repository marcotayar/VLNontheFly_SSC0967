FROM ros:humble-ros-base
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential python3-colcon-common-extensions python3-numpy libeigen3-dev \
    ros-humble-message-filters ros-humble-tf2-ros ros-humble-sensor-msgs-py \
    ros-humble-launch-ros ca-certificates curl && rm -rf /var/lib/apt/lists/*
ARG UPSTREAM_COMMIT=e3842650616cfdf0c3500ba52be5bae70d6f6af4
WORKDIR /opt/vln_ws
# Fetch only the ROS message package from the paper's source tree.
RUN mkdir -p src/quadrotor_msgs && \
    curl -fsSL "https://api.github.com/repos/peDrontonio/VLNontheFly/git/trees/${UPSTREAM_COMMIT}?recursive=1" -o /tmp/tree.json && \
    python3 -c 'import json,os,urllib.request; d=json.load(open("/tmp/tree.json")); prefix="ego-planner-swarm/src/quadrotor_msgs/"; base="https://raw.githubusercontent.com/peDrontonio/VLNontheFly/"+os.environ["UPSTREAM_COMMIT"]+"/"; files=[x["path"] for x in d["tree"] if x["type"]=="blob" and x["path"].startswith(prefix)]; assert files; [(os.makedirs(os.path.dirname("src/quadrotor_msgs/"+p[len(prefix):]),exist_ok=True),urllib.request.urlretrieve(base+p,"src/quadrotor_msgs/"+p[len(prefix):])) for p in files]' && rm /tmp/tree.json
COPY mira_vln src/mira_vln
COPY mira_vln_ego src/mira_vln_ego
RUN source /opt/ros/humble/setup.bash && colcon build --executor sequential --cmake-args -DMIRA_VLN_BUILD_INFERENCE=OFF
COPY docker/entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
