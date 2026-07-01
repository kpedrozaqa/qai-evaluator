Feature: MCP tool-call visibility scenario (FR-10/11/12)

  Scenario: MCP tool recorded
    Given the model under test is "openai:fake-model-placeholder"
    And the prompt is:
      """
      Use the weather tool to get the forecast for today.
      """
    When I run the evaluation
    Then the tool "get_weather" should have been called

  Scenario: No MCP tool invoked
    Given the prompt is:
      """
      Say hello without using any tools.
      """
    When I run the evaluation
    Then no tool should have been called
