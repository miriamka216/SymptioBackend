package fri.evalvo.agent.agent;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

/** Saved agent profile: name, instructions and the default model. */
@Entity
@Table(name = "agent")
public class Agent {

    @Id
    private String agentId;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String modelId;

    @Column(nullable = false, columnDefinition = "TEXT")
    private String instructions;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant updatedAt;

    protected Agent() {
        // for JPA
    }

    public Agent(String agentId, String name, String modelId, String instructions, Instant now) {
        this.agentId = agentId;
        this.name = name;
        this.modelId = modelId;
        this.instructions = instructions;
        this.createdAt = now;
        this.updatedAt = now;
    }

    public String getAgentId() { return agentId; }
    public String getName() { return name; }
    public String getModelId() { return modelId; }
    public String getInstructions() { return instructions; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void setName(String name) { this.name = name; }
    public void setModelId(String modelId) { this.modelId = modelId; }
    public void setInstructions(String instructions) { this.instructions = instructions; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
}
