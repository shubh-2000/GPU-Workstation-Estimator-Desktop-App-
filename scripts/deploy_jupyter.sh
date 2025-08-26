#!/usr/bin/env bash
set -e
# Simple one-user JupyterLab on port 8888 with GPU access (device 0)
docker run -d --name renter1 --gpus '"device=0"' -p 8888:8888   -v $PWD/renter1:/home/jovyan/work   -e JUPYTER_TOKEN="${JUPYTER_TOKEN:-change-me}"   nvcr.io/nvidia/pytorch:24.06-py3 bash -lc "pip install jupyterlab && jupyter lab --ip=0.0.0.0 --no-browser --NotebookApp.token=$JUPYTER_TOKEN"
echo "Open http://<server-ip>:8888/?token=${JUPYTER_TOKEN:-change-me}"
