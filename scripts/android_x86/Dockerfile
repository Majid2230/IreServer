# Host-side Linux tools only. Supply the verified ISO, APK and OBB at runtime.
FROM python:3.11-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y \
    qemu-system-x86 seabios ipxe-qemu adb libarchive-tools socat e2fsprogs \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /vm
CMD ["sleep", "infinity"]
