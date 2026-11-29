#!/bin/sh
# st_sync.sh file... : copy solution files to the box's /workspace/st/solution and compare md5
cd "/d/GPTcode/hackathon/BC Hacks - CSCU Partnership/solution"
scp -q -o StrictHostKeyChecking=no -P 32110 "$@" root@ssh6.vast.ai:/workspace/st/solution/ 2>/dev/null
md5sum "$@" | sed 's/ \*/  /'
ssh -o StrictHostKeyChecking=no -p 32110 root@ssh6.vast.ai "cd /workspace/st/solution && md5sum $*" 2>/dev/null
