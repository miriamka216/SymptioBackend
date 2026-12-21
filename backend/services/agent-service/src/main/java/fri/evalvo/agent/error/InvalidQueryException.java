package fri.evalvo.agent.error;

/** A query parameter has a wrong value (INVALID_QUERY). */
public class InvalidQueryException extends RuntimeException {

    private final String field;

    public InvalidQueryException(String field, String reason) {
        super(reason);
        this.field = field;
    }

    public String field() {
        return field;
    }
}
