package fri.evalvo.runtime.error;

/** The device does not exist (DEVICE_NOT_FOUND). */
public class DeviceNotFoundException extends RuntimeException {

    public DeviceNotFoundException(String deviceId) {
        super("Device " + deviceId + " does not exist.");
    }
}
