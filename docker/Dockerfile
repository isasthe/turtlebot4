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

# ROS discovery for the local simulated fleet.
RUN apt-get update \
    && apt-get install -y --no-install-recommends patch ros-humble-rmw-cyclonedds-cpp \
    && rm -rf /var/lib/apt/lists/*

# One Gazebo Sensors system renders every lidar and camera in the world.
COPY create3-sensors.patch /tmp/create3-sensors.patch
RUN patch --batch --forward \
        /opt/ros/humble/share/irobot_create_description/urdf/create3.urdf.xacro \
        /tmp/create3-sensors.patch \
    && rm /tmp/create3-sensors.patch

COPY simulacao-frota.patch /tmp/simulacao-frota.patch
RUN patch --batch --forward -d /opt/ros/humble/share -p1 -i /tmp/simulacao-frota.patch \
    && rm /tmp/simulacao-frota.patch

# Lidar simulado: o modelo oficial usa 62 Hz; o RPLIDAR A1 real gira a 5,5-10 Hz.
# ISAC_LIDAR_HZ escolhe a taxa na simulação; sem a variável, fica o valor oficial.
RUN sed -i 's/update_rate="62.0"/update_rate="$(optenv ISAC_LIDAR_HZ 62.0)"/' \
        /opt/ros/humble/share/turtlebot4_description/urdf/sensors/rplidar.urdf.xacro \
    && grep -q 'optenv ISAC_LIDAR_HZ' \
        /opt/ros/humble/share/turtlebot4_description/urdf/sensors/rplidar.urdf.xacro

# A Create 3 simula 4 sensores de desnível e 7 de intensidade infravermelha como
# lasers renderizados a 62 Hz: 33 sensores na frota, o maior custo da simulação.
# ISAC_CREATE3_HZ reduz essa taxa; sem a variável, fica o valor oficial.
RUN cd /opt/ros/humble/share/irobot_create_description/urdf/sensors \
    && sed -i 's/update_rate="${update_rate}"/update_rate="$(optenv ISAC_CREATE3_HZ ${update_rate})"/' \
        cliff_sensor.urdf.xacro ir_intensity.urdf.xacro \
    && grep -q 'optenv ISAC_CREATE3_HZ' cliff_sensor.urdf.xacro \
    && grep -q 'optenv ISAC_CREATE3_HZ' ir_intensity.urdf.xacro

# A câmera RGB-D da OAK-D simulada publica a 30 Hz. ISAC_CAMERA_HZ reduz essa taxa (scripts/subir.sh
# --camera-hz); sem a variável, fica o valor oficial de 30 Hz.
RUN sed -i 's|<update_rate>30</update_rate>|<update_rate>$(optenv ISAC_CAMERA_HZ 30)</update_rate>|' \
        /opt/ros/humble/share/turtlebot4_description/urdf/sensors/oakd.urdf.xacro \
    && grep -q 'optenv ISAC_CAMERA_HZ' \
        /opt/ros/humble/share/turtlebot4_description/urdf/sensors/oakd.urdf.xacro

# Visão por YOLOE (missao/detectores.py, docs/sistema/visao.md). PyTorch só CPU: o PC não tem GPU
# NVIDIA, e o pacote padrão puxaria ~3 GB de CUDA. numpy < 2: o cv_bridge e o OpenCV do ROS Humble
# foram compilados com numpy 1.x (o 1.26 é compatível com o 1.21 do apt). O CLIP da Ultralytics
# tokeniza o texto das classes do YOLOE; o pip 22 do Ubuntu 22.04 o instala como "UNKNOWN", daí o
# pip atualizado. Os pesos ficam em /work/.cache/visao (YOLO_CONFIG_DIR).
RUN apt-get update \
    && apt-get install -y --no-install-recommends git python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m pip install --no-cache-dir --upgrade pip \
    && pip3 install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        torch==2.14.1 torchvision==0.29.2 \
    && pip3 install --no-cache-dir "numpy<2" ultralytics==8.4.225 \
        git+https://github.com/ultralytics/CLIP.git \
    && bash -c '. /opt/ros/humble/setup.bash && python3 -c "import cv_bridge, torch, ultralytics, clip, numpy; print(torch.__version__, ultralytics.__version__, numpy.__version__)"'
ENV YOLO_CONFIG_DIR=/work/.cache/visao/ultralytics

# Teleop por teclado no laboratório (mapeamento com SLAM sem o controle Bluetooth).
# compressed-image-transport: o RViz lê a câmera do robô comprimida (~0,7 MB/s em vez de ~4 MB/s pelo Wi-Fi).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ros-humble-teleop-twist-keyboard \
        ros-humble-compressed-image-transport \
    && rm -rf /var/lib/apt/lists/*

# Match the host user's file ownership without an anonymous UID in the shell.
ARG HOST_UID=1000
ARG HOST_GID=1000
ARG HOST_RENDER_GID
RUN (getent group "${HOST_GID}" >/dev/null || groupadd --gid "${HOST_GID}" isac) \
    && useradd --uid "${HOST_UID}" --gid "${HOST_GID}" \
        --create-home --shell /bin/bash isac \
    && if [ -n "${HOST_RENDER_GID}" ] && ! getent group "${HOST_RENDER_GID}" >/dev/null; then \
         groupadd --gid "${HOST_RENDER_GID}" host_render; \
       fi

WORKDIR /work
