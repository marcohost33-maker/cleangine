#!/bin/sh
set -eu
cd "$(dirname "$0")"
g++ -std=c++17 -O3 -Wall -Wextra -Werror -fPIC -shared bareiss.cpp -o libcg_gmp.so.tmp -lgmpxx -lgmp
mv libcg_gmp.so.tmp libcg_gmp.so
