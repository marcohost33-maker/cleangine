#!/bin/sh
set -eu
cd "$(dirname "$0")"
g++ -std=c++17 -O3 -Wall -Wextra -Werror -fPIC -shared tensor.cpp -o libcg_tensor.so.tmp -lgmpxx -lgmp
mv libcg_tensor.so.tmp libcg_tensor.so
