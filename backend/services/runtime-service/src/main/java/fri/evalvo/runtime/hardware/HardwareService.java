package fri.evalvo.runtime.hardware;

import fri.evalvo.runtime.error.DeviceNotFoundException;
import fri.evalvo.runtime.hardware.HardwareResponse.Cpu;
import fri.evalvo.runtime.hardware.HardwareResponse.Gpu;
import fri.evalvo.runtime.hardware.HardwareResponse.Ram;
import java.io.File;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * Reads CPU, RAM and disk of the device in evalvo.device-id.
 * The whole system always runs in Docker, so this service reads what Docker gives it (on Mac and Windows the Docker VM),
 * not the whole computer. RAM comes from /proc/meminfo, which exists only on Linux, so the service does not work outside Docker.
 */
@Service
public class HardwareService {

    private static final Path MEM_INFO = Path.of("/proc/meminfo");
    private final String deviceId;
    private final File disk;

    public HardwareService(@Value("${evalvo.device-id}") String deviceId, @Value("${evalvo.disk-path}") String diskPath) {
        this.deviceId = deviceId;
        this.disk = new File(diskPath);
    }

    public HardwareResponse hardware(String deviceId) {
        if (!this.deviceId.equals(deviceId)) {
            throw new DeviceNotFoundException(deviceId);
        }
        int logicalCores = Runtime.getRuntime().availableProcessors();
        List<String> memInfo = readMemInfo();
        long totalRam = memInfoBytes(memInfo, "MemTotal");
        long availableRam = memInfoBytes(memInfo, "MemAvailable");
        List<Gpu> gpus = List.of();  // Java cannot read GPUs
        long freeDisk = disk.getUsableSpace();
        Instant capturedAt = Instant.now().truncatedTo(ChronoUnit.SECONDS);  // UTC without milliseconds

        return new HardwareResponse(deviceId, new Cpu(logicalCores), new Ram(totalRam, availableRam), gpus, freeDisk, capturedAt);
    }

    private static List<String> readMemInfo() {
        try {
            return Files.readAllLines(MEM_INFO);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** Returns one value from /proc/meminfo in bytes. */
    private static long memInfoBytes(List<String> memInfo, String key) {
        return memInfo.stream()
                .filter(line -> line.startsWith(key + ":"))
                .map(line -> line.replaceAll("\\D", ""))  // keep only the digits
                .mapToLong(kilobytes -> Long.parseLong(kilobytes) * 1024)
                .findFirst()
                .orElseThrow(() -> new IllegalStateException(key + " is missing in " + MEM_INFO));
    }
}
