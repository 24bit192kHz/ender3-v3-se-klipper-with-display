#!/bin/bash
# Test script for continuous integration.

# Stop script early on any error; check variables
set -eu

# Paths to tools installed by ci-install.sh
MAIN_DIR=${PWD}
BUILD_DIR=${PWD}/ci_build
export PATH=${BUILD_DIR}/pru-elf/bin:${PATH}
export PATH=${BUILD_DIR}/or1k-elf/bin:${PATH}
PYTHON=${BUILD_DIR}/python-env/bin/python
PYTHON2=${BUILD_DIR}/python2-env/bin/python


######################################################################
# Section grouping output message helpers
######################################################################

start_test()
{
    echo "::group::=============== $1 $2"
    set -x
}

finish_test()
{
    set +x
    echo "=============== Finished $2"
    echo "::endgroup::"
}


######################################################################
# Check for whitespace errors
######################################################################

start_test check_whitespace "Check whitespace"
./scripts/check_whitespace.sh
finish_test check_whitespace "Check whitespace"


######################################################################
# Run compile tests for several different MCU types
######################################################################

DICTDIR=${BUILD_DIR}/dict
mkdir -p ${DICTDIR}

build_target() {
    # one MCU config, in the current directory
    TARGET=$1
    make clean
    make distclean
    unset CC
    cp ${TARGET} .config
    make olddefconfig
    make V=1
    size out/*.elf
    ./scripts/check-software-div.sh .config out/*.elf
    cp out/klipper.dict ${DICTDIR}/$(basename ${TARGET} .config).dict
}

if [ "${CI_PARALLEL:-1}" -gt 1 ]; then
    # build the configs side by side, each in its own copy of the tree
    PARDIR=$(mktemp -d)
    export DICTDIR PARDIR MAIN_DIR
    export -f build_target
    ls test/configs/*.config | xargs -P ${CI_PARALLEL} -I{} bash -c '
        T={}; N=$(basename $T .config); W=${PARDIR}/$N; mkdir -p $W
        tar -C ${MAIN_DIR} --exclude=./.git --exclude=./ci_build --exclude=./out -cf - . | tar -C $W -xf -
        if (cd $W && build_target $T) > ${PARDIR}/$N.log 2>&1; then echo ok > ${PARDIR}/$N.ok; fi
        rm -rf $W'
    FAILED=0
    for TARGET in test/configs/*.config ; do
        N=$(basename ${TARGET} .config)
        start_test mcu_compile "$TARGET"
        cat ${PARDIR}/$N.log
        finish_test mcu_compile "$TARGET"
        [ -f ${PARDIR}/$N.ok ] || { echo "FAILED: $TARGET"; FAILED=1; }
    done
    rm -rf ${PARDIR}
    [ $FAILED -eq 0 ]
else
    for TARGET in test/configs/*.config ; do
        start_test mcu_compile "$TARGET"
        build_target ${TARGET}
        finish_test mcu_compile "$TARGET"
    done
fi


######################################################################
# Verify klippy host software
######################################################################

# Python 3 only: the Ender 3 V3 SE display modules use Python 3 syntax
start_test klippy "Test klippy import (Python3)"
$PYTHON klippy/klippy.py --import-test
finish_test klippy "Test klippy import (Python3)"


start_test klippy "Test invoke klippy (Python3)"
if [ "${CI_PARALLEL:-1}" -gt 1 ]; then
    # tests write fixed temp files in the current directory: one tree copy per batch
    PARDIR=$(mktemp -d)
    export PARDIR MAIN_DIR PYTHON DICTDIR
    ls test/klippy/*.test | xargs -P ${CI_PARALLEL} -n 3 bash -c '
        W=$(mktemp -d -p ${PARDIR})
        tar -C ${MAIN_DIR} --exclude=./.git --exclude=./ci_build --exclude=./out -cf - . | tar -C $W -xf -
        cd $W && $PYTHON scripts/test_klippy.py -d ${DICTDIR} "$@"' _
    RES=$?
    rm -rf ${PARDIR}
    [ $RES -eq 0 ]
else
    $PYTHON scripts/test_klippy.py -d ${DICTDIR} test/klippy/*.test
fi
finish_test klippy "Test invoke klippy (Python3)"
