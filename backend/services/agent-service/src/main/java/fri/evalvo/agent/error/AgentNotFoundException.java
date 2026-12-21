package fri.evalvo.agent.error;

/** The agent does not exist (AGENT_NOT_FOUND). */
public class AgentNotFoundException extends RuntimeException {

    public AgentNotFoundException(String agentId) {
        super("Agent " + agentId + " does not exist.");
    }
}
