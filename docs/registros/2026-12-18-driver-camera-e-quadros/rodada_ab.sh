# Roda NO ROBÔ: bash rodada_ab.sh <rótulo> <ordem: 250-640 | 640-250>. Captura e mede as duas configurações, com RGBD ligado.
source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True; ns=$ROBOT_NAMESPACE; cd /tmp
cfg() {  # $1 = tamanho, $2 = fps
  local t0=$(date +%s)
  for p in "rgb.i_preview_width $1" "rgb.i_preview_height $1" "rgb.i_fps $2"; do timeout 30 ros2 param set $ns/oakd $p >/dev/null; done
  timeout 60 ros2 service call $ns/oakd/stop_camera std_srvs/srv/Trigger '{}' >/dev/null
  timeout 90 ros2 service call $ns/oakd/start_camera std_srvs/srv/Trigger '{}' >/dev/null
  sleep 10; echo "troca para $1 @ $2 Hz: $(( $(date +%s)-t0 )) s"
}
medir() {  # banda, taxa e CPU de um tópico (assinado no próprio robô)
  (timeout 12 ros2 topic bw $1 2>&1 | grep -E "B/s" | tail -1 > /tmp/bw.txt &)
  sleep 8; local cpu=$(top -bn1 | awk '/component_conta|compone/ {print $9; exit}'); sleep 5
  echo "  $(basename $(dirname $1))/$(basename $1): $(cat /tmp/bw.txt) | $(timeout 8 ros2 topic hz $1 2>&1 | grep 'average rate' | tail -1) | CPU container câmera ${cpu}%"
}
captura() {  # $1 = tamanho
  python3 isac_capturar.py /tmp/ab2/$rotulo/$1 30 0.2 5
  medir $ns/oakd/rgb/preview/image_raw/compressed
  medir $ns/oakd/stereo/image_raw/compressedDepth
}
rotulo=$1; atual=$(timeout 20 ros2 param get $ns/oakd rgb.i_preview_width | grep -o '[0-9]*$')
echo "### $rotulo, pipeline $(timeout 20 ros2 param get $ns/oakd camera.i_pipeline_type | tail -1)"
for tam in ${2//-/ }; do
  fps=$([ $tam = 250 ] && echo 30.0 || echo 10.0)
  [ "$tam" != "$atual" ] && cfg $tam $fps && atual=$tam
  captura $tam
done
echo "temp $(vcgencmd measure_temp) | over-current $(sudo -n journalctl -k --since '-10min' | grep -ci over-current)"
