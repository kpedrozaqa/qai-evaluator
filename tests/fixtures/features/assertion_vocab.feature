Feature: Assertion vocabulary coverage (FR-04c)

  Scenario: Text contains assertion pass
    Given the prompt is:
      """
      Say the word hello.
      """
    When I run the evaluation
    Then the response should contain "hello"

  Scenario: Regex assertion pass
    Given the prompt is:
      """
      Output a number between 1 and 9.
      """
    When I run the evaluation
    Then the response should match the pattern "\\d"

  Scenario: JSON schema assertion pass
    Given the prompt is:
      """
      Return a JSON object with a key called "status".
      """
    When I run the evaluation
    Then the response should match the JSON schema "schemas/status_schema.json"

  Scenario: Tool call assertion pass
    Given the model under test is "openai:fake-model-placeholder"
    And the prompt is:
      """
      Call the search tool to find the weather.
      """
    When I run the evaluation
    Then the tool "search" should have been called

  Scenario: No tool call assertion pass
    Given the prompt is:
      """
      Just reply with a greeting. Do not call any tools.
      """
    When I run the evaluation
    Then no tool should have been called
