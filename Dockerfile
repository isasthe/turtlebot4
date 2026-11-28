FROM ros:humble-ros-base-jammy

# Fortress for Jammy, following Gazebo's binary installation guide.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -fsSL https://packages.osrfoundation.org/gazebo.gpg \
        -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && printf 'deb [arch=%s signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable jammy main\n' \
        "$(dpkg --print-architecture)" > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        ignition-fortress \
        libgl1-mesa-dri \
        ros-humble-irobot-create-nodes \
        ros-humble-turtlebot4-desktop \
        ros-humble-turtlebot4-simulator \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /work
