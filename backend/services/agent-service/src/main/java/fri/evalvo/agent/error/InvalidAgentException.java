package fri.evalvo.agent.error;

import fri.evalvo.agent.error.ErrorResponse.InvalidField;
import java.util.List;

/** The agent has an empty or too long field (INVALID_AGENT). */
public class InvalidAgentException extends RuntimeException {

    private final List<InvalidField> fields;

    public InvalidAgentException(List<InvalidField> fields) {
        super("The agent has an invalid value.");
        this.fields = List.copyOf(fields);
    }

    public List<InvalidField> fields() {
        return fields;
    }
}
