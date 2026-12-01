#!/bin/bash
set -euo pipefail
./build-wsl.sh --help
for args in '--profile unknown' '--profile network --source upstream' '--bogus' '--suite' '--suite yangtze' '--arch riscv64' '--source upstream --suite huanghe' '--mirror http://invalid' '--output .'; do
    # Intentional splitting of fixed argument lists.
    # shellcheck disable=SC2086
    if ./build-wsl.sh $args; then exit 1; fi
done
