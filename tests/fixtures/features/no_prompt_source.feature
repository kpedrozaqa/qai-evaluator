Feature: Missing prompt-source — neither mode present (FR-04b rejection fixture)

  Scenario: No prompt source at all
    When I run the evaluation
    Then the response should contain "hello"
