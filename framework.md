# **Overall Framework of the SQL Agent Project Extended from SSL-SQL**

## **1. Project Name**

**Schema-Retrieval SQL Agent (SRSA)**

A possible full name is: **A Multi-Stage Agentic Text-to-SQL System for Complex Database Question Answering**

------



## **2. Project Positioning**

This project is an agent-based extension of the original SSL-SQL framework.

The original SSL-SQL mainly focuses on the core Text-to-SQL generation problem, with key capabilities including schema element extraction, structure-aware retrieval, complexity-aware generation, and execution-feedback-based refinement.

To further improve usability, interactivity, and extensibility in real-world scenarios, this project upgrades SSL-SQL from a **single-round SQL generation framework** into an **intelligent agent system for database question answering**.

Unlike traditional Text-to-SQL systems that only generate SQL once, this agent framework builds a complete closed loop around:

- user intent understanding,
- information completion,
- schema grounding,
- retrieval enhancement,
- SQL planning,
- execution validation,
- automatic error repair,
- and response organization.

As a result, the system is no longer just a SQL generator, but an autonomous assistant capable of handling database querying tasks in a more reliable and interactive manner.

------



## **3. Project Goals**



The goal of this project is to build a database question answering agent with capabilities in task understanding, clarification, structured planning, SQL generation, execution verification, and answer feedback. The system is designed for complex, multi-turn, and real-world natural language querying scenarios, enabling non-technical users to interact with relational databases through natural language.



The main objectives are:



1. Upgrade the original “schema extraction + structural retrieval + LLM generation” pipeline in SSL-SQL into a collaborative agent workflow.
2. Enable the system to identify user intent and extract missing query slots, while actively asking clarification questions when the user request is incomplete.
3. Introduce task planning before SQL generation, so that complex queries can be handled in a more controllable and interpretable way.
4. Add execution validation, error localization, and automatic repair after SQL generation to improve executability and correctness.
5. Produce not only SQL queries, but also natural language explanations of the results, improving its usability in ChatBI, data analysis assistants, and enterprise copilot scenarios.





------





## **4. Overall Design**





The system adopts a four-layer architecture:



- **User Layer**
- **Agent Control Layer**
- **Capability Layer**
- **Tool Layer**





This design extends the relatively static Text-to-SQL pipeline into a dynamic, decision-driven agent system.





### **4.1 User Layer**





The user layer is the entry point of the system and is responsible for receiving natural language questions. User inputs may be complete, but they may also be incomplete, ambiguous, or underspecified, such as:



- “Help me find the best-selling products recently.”
- “Which stores performed poorly this month?”





Therefore, the system must first analyze user intent and determine whether important query slots are missing, such as:



- time range,
- metric definition,
- filtering conditions,
- sorting criteria,
- aggregation targets.





If the system determines that a high-confidence SQL query cannot be generated directly, it triggers a clarification mechanism and asks follow-up questions to complete the missing constraints. For example:



- Does “recently” mean the last 7 days, the last 30 days, or the current month?
- Does “performed poorly” refer to sales volume, revenue, or profit margin?





This turns the system from a passive SQL generator into an active and interactive agent.





### **4.2 Agent Control Layer**





The Agent Control Layer is the core of the entire system. It is responsible for task decomposition, module scheduling, state management, and workflow orchestration. It does not directly generate SQL; instead, it decides which stage the current task should enter.



This layer mainly contains the following modules:





#### **(1) Intent Parsing and Slot Identification Agent**



This module identifies the task type of the user query, such as:



- statistical query,
- filtering query,
- sorting query,
- aggregation analysis,
- multi-table relational query.





It also extracts key slots such as time, entity, metric, filtering condition, and grouping dimension.





#### **(2) Clarification Decision Agent**



When the user query is incomplete, this module determines whether clarification is necessary based on the database schema, dialogue history, and business constraints, and then generates targeted follow-up questions.





#### **(3) Task Planning Agent**



After the query becomes sufficiently clear, this module does not immediately output SQL. Instead, it first generates an intermediate task plan, for example:



- determine the target tables,
- identify join paths,
- locate filtering conditions,
- decide aggregation and sorting strategies.





This step transforms Text-to-SQL from a direct generation task into a more controlled step-by-step planning problem.





#### **(4) Execution Control Agent**



This module coordinates the downstream process, including schema retrieval, structural example retrieval, SQL generation, database execution, error feedback, and automatic repair. It maintains the current task state and ensures the whole process forms a closed loop.





### **4.3 Capability Layer**





The Capability Layer inherits the core methodological strengths of SSL-SQL and serves as the reasoning and generation engine of the agent. It mainly includes the following components:





#### **(1) Schema Element Extraction Module**



This module inherits the core design of SSL-SQL. It extracts the most relevant tables, columns, and primary-foreign key relations from the global database schema graph and constructs a query-specific subgraph. Its purpose is to narrow the search space and reduce interference from irrelevant schema components.





#### **(2) Structural Example Retrieval Module**



This module retrieves the most semantically and structurally similar question-SQL examples from a pre-built repository, providing few-shot structural references for the large language model. Unlike standard RAG, this module emphasizes not only semantic similarity but also SQL structural similarity, such as whether the query involves:



- joins,
- group by,
- nested queries,
- having clauses,
- set operations.







#### **(3) Complexity-Aware Generation Module**



This module selects different prompting strategies according to query complexity. Simple questions use lightweight prompts; multi-table queries include relation constraints; nested or difficult queries are guided by step-by-step reasoning, join-path constraints, and complex examples. This reduces the risk of failure when the LLM directly generates complex SQL.





#### **(4) SQL Validation and Self-Repair Module**



This module executes the generated SQL and checks whether it is correct. If problems occur, such as:



- syntax errors,
- non-existent fields,
- incorrect joins,
- aggregation conflicts,
- empty or abnormal results,





the error messages are fed back to the model for iterative repair. Compared with one-shot generation, this module provides an execution-driven closed-loop optimization mechanism.





#### **(5) Result Explanation Module**



After obtaining the final correct SQL, the system converts the execution result into a user-friendly natural language answer. It may also provide the SQL statement itself, a summary of the query logic, or explanations of metric definitions, improving transparency and interpretability.





### **4.4 Tool Layer**





The Tool Layer provides external support for the agent, mainly including:



1. **Schema Graph Construction Tool**

   Builds a graph representation of tables, columns, and primary-foreign key relations.

2. **Vector Retrieval Tool**

   Supports similarity retrieval over question examples, structural templates, and business knowledge.

3. **SQL Executor**

   Connects to the database, executes queries, and returns execution results or error messages.

4. **Metadata Management Tool**

   Stores column descriptions, table meanings, business metrics, and alias mappings.

5. **Conversation Memory Module**

   Maintains multi-turn dialogue context and supports follow-up queries after user clarification.

6. **Logging and Monitoring Module**

   Records every decision step, generated SQL, execution feedback, and repair process for later analysis and system improvement.





------





## **5. System Workflow**





The agent system operates as follows:





### **Step 1: Receive User Query**





The user inputs a natural language question. The system first determines whether the query belongs to the database question answering domain.





### **Step 2: Intent Parsing and Slot Extraction**





The system extracts the core information from the question, including:



- target entity,
- time range,
- metric type,
- filtering conditions,
- sorting requirements.







### **Step 3: Missing Information Detection and Clarification**





If key slots are missing, the system triggers the clarification mechanism and asks follow-up questions to complete the required constraints.





### **Step 4: Schema Subgraph Extraction**





Based on the user query and the completed constraints, the system extracts the relevant tables, columns, and join relations from the global schema graph to form a task-specific schema subgraph.





### **Step 5: Structural Example Retrieval**





The system retrieves structurally similar question-SQL pairs from the example repository to provide reference templates for SQL generation.





### **Step 6: Task Planning**





Given the user query, schema subgraph, and retrieved examples, the system generates an intermediate reasoning plan, such as:



- what the target entity is,
- which tables are involved,
- how these tables should be joined,
- which filters are required,
- whether aggregation, sorting, grouping, or nesting is needed.







### **Step 7: SQL Generation**





Based on the planning result and complexity-aware prompting strategy, the large language model generates an initial SQL query.





### **Step 8: Execution Validation**





The SQL query is executed against the database, and the system checks for syntax errors, execution errors, or semantic inconsistencies.





### **Step 9: Automatic Repair**





If execution fails or the result is abnormal, the system sends the error feedback back to the model and iteratively revises the SQL until a valid result is obtained or the maximum number of iterations is reached.





### **Step 10: Answer Generation**





The system outputs the final SQL result and presents the answer in natural language. If necessary, it can also display the SQL statement and the core reasoning path.



------





## **6. Relationship with the Original SSL-SQL**





This agent project is not a replacement for SSL-SQL, but rather an extension of its capability boundary. The original SSL-SQL is primarily a high-performance Text-to-SQL framework whose focus is improving SQL generation accuracy through schema extraction, structural retrieval, and complexity-aware generation.



The extended agent project embeds these capabilities into an interactive, plannable, repairable, and explainable intelligent system.



In short:



- **SSL-SQL answers the question: “How can we generate more accurate SQL?”**
- **SQL Agent answers the question: “How can we complete a database question answering task like an intelligent assistant?”**





The former is the core algorithmic framework, while the latter is the system-level upgrade for real-world applications.



------





## **7. Key Innovations**







### **7.1 From One-Shot Generation to Closed-Loop Task Completion**





Traditional Text-to-SQL methods usually map a question directly to SQL. This project introduces user understanding, clarification, planning, execution validation, and repair, forming a complete closed loop.





### **7.2 Combining Structural Retrieval with Agentic Planning**





The project inherits the structural retrieval advantage of SSL-SQL and further introduces a planning agent. Complex SQL generation no longer relies purely on end-to-end LLM generation, but is supported by intermediate reasoning steps to reduce error rates.





### **7.3 Multi-Turn Interaction for Real-World Scenarios**





The system can actively ask clarification questions when user requests are incomplete and can maintain contextual memory across multiple rounds, making it more practical for real-world BI and enterprise database querying scenarios.





### **7.4 Execution-Driven Self-Repair**





The project does not stop at generating SQL. Instead, it uses database execution feedback to automatically repair SQL, improving executability and practical reliability.





### **7.5 Balancing Research Value and Engineering Potential**





The system preserves the research strengths of schema extraction, structural alignment, and complex SQL generation, while also demonstrating clear engineering potential for future ChatBI, intelligent reporting assistants, and enterprise data copilot products.



------





## **8. Optional Multi-Agent Role Design**





To better present this system as an agent project, it can be further decomposed into multiple collaborative agents:



1. **Query Understanding Agent**

   Responsible for intent recognition, slot extraction, and query type classification.

2. **Clarification Agent**

   Responsible for asking follow-up questions when the user query is incomplete.

3. **Schema Routing Agent**

   Responsible for locating relevant tables, columns, and join paths.

4. **Retrieval Agent**

   Responsible for retrieving structurally similar question-SQL examples.

5. **Planning Agent**

   Responsible for decomposing complex problems into executable SQL planning steps.

6. **SQL Generation Agent**

   Responsible for generating SQL based on prompts and planning outputs.

7. **Execution Agent**

   Responsible for executing SQL and returning results or error messages.

8. **Repair Agent**

   Responsible for iteratively revising SQL according to execution feedback.

9. **Response Agent**

   Responsible for transforming database results into user-friendly natural language responses.





This multi-agent design highlights modularity, extensibility, and agent collaboration, which is more aligned with current mainstream presentations of LLM-based agent systems.



------





## **9. Resume / Project Description Version**







### **Version 1: System-Oriented**





Designed and implemented an agentic Text-to-SQL system for complex database question answering, integrating schema extraction, structural retrieval, task planning, SQL generation, execution validation, and automatic repair into a unified framework. The system can automatically identify user intent, clarify missing constraints, plan multi-table join paths, and iteratively refine SQL using database execution feedback, improving both accuracy and executability in complex query scenarios.





### **Version 2: Technology-Oriented**





Built a multi-stage Text-to-SQL agent based on large language models, combining schema graph grounding, structural example retrieval, complexity-aware prompting, and execution-driven self-repair to achieve closed-loop SQL generation from natural language. The system supports multi-turn clarification, query planning, and result explanation, making it suitable for enterprise database QA and ChatBI applications.





### **Version 3: Engineering-Oriented**





Developed an intelligent database question answering agent for enterprise analytics scenarios, supporting natural language query understanding, slot clarification, schema routing, SQL generation, and execution-feedback-based repair. By introducing structural retrieval and task planning mechanisms, the system improves robustness and interpretability in complex multi-table and nested-query scenarios.



------





## **10. Future Extensions**





Possible future directions include:



1. Integrating business knowledge bases so that SQL generation is aligned with business metric definitions.
2. Adding permission control modules to support table-level and field-level access constraints.
3. Extending output forms from plain answers to charts, reports, and natural language analytical summaries.
4. Introducing user preference memory for personalized query recommendations.
5. Adding cost-aware scheduling strategies to dynamically select small or large models depending on query complexity.
6. Supporting multi-source querying by incorporating relational databases, data warehouses, and document knowledge into the same agent workflow.





------





## **11. Conclusion**





The SQL Agent project extended from SSL-SQL essentially upgrades a high-performance Text-to-SQL framework into an intelligent database question answering system with capabilities in understanding, clarification, planning, execution, repair, and explanation.



It preserves the original strengths of SSL-SQL in schema extraction and structural retrieval, while further introducing agentic workflow orchestration and closed-loop execution. As a result, it is more suitable for resume presentation, project reports, and real-world system deployment.



From a project-positioning perspective, it is no longer just a system for “generating SQL,” but an **intelligent agent that can autonomously complete database question answering tasks**.

