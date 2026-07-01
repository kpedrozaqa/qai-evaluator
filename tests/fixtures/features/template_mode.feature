Feature: Template-file prompt mode scenario (FR-04a)

  Scenario: Template prompt with variable
    Given the prompt template is "templates/greeting.txt"
    And the template variable "name" is "Alice"
    When I run the evaluation
    Then the response should contain "hello"
