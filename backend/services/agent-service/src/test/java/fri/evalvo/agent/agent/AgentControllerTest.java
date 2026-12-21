package fri.evalvo.agent.agent;

import static org.hamcrest.Matchers.hasSize;
import static org.hamcrest.Matchers.nullValue;
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AgentControllerTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    AgentRepository agentRepository;

    @BeforeEach
    void clean() {
        agentRepository.deleteAll();
    }

    private String create(String name, String instructions) throws Exception {
        String body = """
                {"name": "%s", "model_id": "mdl_local_01", "instructions": "%s"}
                """.formatted(name, instructions);
        String json = mvc.perform(post("/api/v1/agents").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();
        return JsonPath.read(json, "$.agent_id");
    }

    @Test
    void createdAgentCanBeReadAgain() throws Exception {
        String id = create("Stručný asistent", "Odpovedaj stručne.");

        mvc.perform(get("/api/v1/agents/" + id))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.agent_id").value(startsWith("agent_")))
                .andExpect(jsonPath("$.name").value("Stručný asistent"))
                .andExpect(jsonPath("$.model_id").value("mdl_local_01"))
                .andExpect(jsonPath("$.instructions").value("Odpovedaj stručne."));
    }

    @Test
    void moreAgentsWithDifferentInstructionsAreListed() throws Exception {
        create("A", "Prvé inštrukcie");
        create("B", "Druhé inštrukcie");

        mvc.perform(get("/api/v1/agents"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items", hasSize(2)))
                .andExpect(jsonPath("$.items[0].instructions").doesNotExist())
                .andExpect(jsonPath("$.next_cursor").value(nullValue()));
    }

    @Test
    void listIsPagedWithCursor() throws Exception {
        create("A", "x");
        create("B", "y");
        create("C", "z");

        String json = mvc.perform(get("/api/v1/agents").param("limit", "2"))
                .andExpect(jsonPath("$.items", hasSize(2)))
                .andReturn().getResponse().getContentAsString();
        String cursor = JsonPath.read(json, "$.next_cursor");

        mvc.perform(get("/api/v1/agents").param("limit", "2").param("cursor", cursor))
                .andExpect(jsonPath("$.items", hasSize(1)))
                .andExpect(jsonPath("$.next_cursor").value(nullValue()));
    }

    @Test
    void emptyInstructionsAreRejected() throws Exception {
        mvc.perform(post("/api/v1/agents").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"name\": \"A\", \"model_id\": \"mdl_local_01\", \"instructions\": \"  \"}"))
                .andExpect(status().isUnprocessableContent())
                .andExpect(jsonPath("$.error.code").value("INVALID_AGENT"))
                .andExpect(jsonPath("$.error.details.fields[0].field").value("instructions"));
    }

    @Test
    void unknownAgentReturns404() throws Exception {
        mvc.perform(get("/api/v1/agents/agent_missing"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error.code").value("AGENT_NOT_FOUND"));
    }

    @Test
    void patchChangesOnlySentFields() throws Exception {
        String id = create("A", "Staré inštrukcie");

        mvc.perform(patch("/api/v1/agents/" + id).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"instructions\": \"Nové inštrukcie\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("A"))
                .andExpect(jsonPath("$.instructions").value("Nové inštrukcie"));

        mvc.perform(get("/api/v1/agents/" + id))
                .andExpect(jsonPath("$.instructions").value("Nové inštrukcie"));
    }

    @Test
    void limitOutOfRangeIsRejected() throws Exception {
        mvc.perform(get("/api/v1/agents").param("limit", "0"))
                .andExpect(status().isUnprocessableContent())
                .andExpect(jsonPath("$.error.code").value("INVALID_QUERY"));
    }
}
