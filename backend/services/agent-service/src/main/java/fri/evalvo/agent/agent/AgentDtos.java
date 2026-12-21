package fri.evalvo.agent.agent;

import java.util.List;

/** JSON bodies of the /api/v1/agents endpoints. */
public final class AgentDtos {

    private AgentDtos() {}

    /** POST body. All fields are required. */
    public record CreateAgentRequest(String name, String modelId, String instructions) {}

    /** PATCH body. A missing (null) field stays unchanged. */
    public record UpdateAgentRequest(String name, String modelId, String instructions) {}

    /** Full agent, returned by POST, GET detail and PATCH. */
    public record AgentResponse(String agentId, String name, String modelId, String instructions) {
        static AgentResponse of(Agent agent) {
            return new AgentResponse(agent.getAgentId(), agent.getName(), agent.getModelId(), agent.getInstructions());
        }
    }

    /** One item of the agent list, without the instructions. */
    public record AgentSummary(String agentId, String name, String modelId) {
        static AgentSummary of(Agent agent) {
            return new AgentSummary(agent.getAgentId(), agent.getName(), agent.getModelId());
        }
    }

    public record AgentPage(List<AgentSummary> items, String nextCursor) {}
}
