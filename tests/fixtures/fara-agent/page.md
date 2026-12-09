# io_uring and the kernel attack surface

io_uring moved a large part of the system-call interface into a shared submission and
completion ring, and that design has consequences for how the kernel validates work.

## Why the shape matters

A submission queue entry is prepared by userspace and consumed by the kernel without a
trap per operation, so the kernel must copy and validate every field it trusts. Personal
information is not involved; the risk is memory safety.

## What changed in 6.1

The 6.1 series added a per-ring workqueue flag and tightened the restrictions on
personality registration. The patch series is small, but the invariant it protects is not:
a ring must never resolve an object from another ring's identity table.

## Reading the source

Start at io_uring/io_uring.c, then follow io_submit_sqe into the opcode tables. The
interesting failures are the ones where a missing check compiles cleanly and only shows up
under a fuzzer with an unusual flag combination.
