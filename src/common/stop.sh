#!/bin/bash

SERVER=$1

ps -ef | grep ${SERVER} | grep -v 'ssh'| grep -v 'grep' | grep -v 'bash -c' | grep -v "stop.sh"

PID=`ps -ef | grep ${SERVER} | grep -v 'ssh'| grep -v 'grep' | grep -v 'bash -c' | grep -v "stop.sh" | awk '{print $2}'`

echo "Check pid ====> ${PID}"
test "$PID" && kill -9 ${PID} || echo "No ${SERVER} process."

exit 0
