# List SIMD inspection recipes.
[private]
default:
    @just --list

# Count SIMD vector instructions in ./vector.so.
objdump-vector:
    objdump -d -M intel vector.so | rg 'addps|mulps|vmov|vadd|vmul|vfma|vxor' | wc -l

# Count SIMD vector instructions in $CUBRID/lib/libcubrid.so.
objdump-libcubrid:
    objdump -d -M intel $CUBRID/lib/libcubrid.so | rg 'addps|mulps|vmov|vadd|vmul|vfma|vxor' | wc -l
