#pragma once
#define ST_ALIGNMENT 64
#define ST_TRACE 1
#define ST_HISTORY 256
#define ST_HTTP 1
#define ST_CPU 1
#define ST_MEMORY 1
#define ST_LIVE_POOL 1
#define ST_CLASSES(X) \
 X(0,64,512) \
 X(1,256,256) \
 X(2,1024,128) \
 X(3,4096,96) \
 X(4,16384,64) \
 X(5,65536,32)
