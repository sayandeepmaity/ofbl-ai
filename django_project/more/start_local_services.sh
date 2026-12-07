#!/bin/bash
# Local service helper for OFBL AI backing services

echo "Starting mongo"
sudo systemctl start mongod.service

echo "Starting qdrant"
docker start qdrant_server

echo "Starting rabbitmq"
sudo systemctl start rabbitmq-server.service
