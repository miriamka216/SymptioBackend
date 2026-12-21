package fri.evalvo.model.error;

/** Runtime Service of the device does not answer (DEVICE_UNAVAILABLE). */
public class DeviceUnavailableException extends RuntimeException {

    public DeviceUnavailableException(String deviceId) {
        super("Device " + deviceId + " is not responding.");
    }
}
