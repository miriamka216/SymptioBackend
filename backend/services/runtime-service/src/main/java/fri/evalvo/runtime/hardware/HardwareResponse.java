package fri.evalvo.runtime.hardware;

import java.time.Instant;
import java.util.List;

/** JSON response with the CPU, RAM, GPUs and free disk of a device. */
public record HardwareResponse(String deviceId, Cpu cpu, Ram ram, List<Gpu> gpus,
                               long diskAvailableBytes, Instant capturedAt) {

    public record Cpu(int logicalCores) {}
    public record Ram(long totalBytes, long availableBytes) {}
    public record Gpu(String name, long vramTotalBytes, long vramAvailableBytes) {}
}
