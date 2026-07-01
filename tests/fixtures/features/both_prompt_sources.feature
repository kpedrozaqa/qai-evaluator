Feature: Ambiguous prompt-source — both modes present (FR-04b rejection fixture)

  Scenario: Ambiguous prompt both inline and template
    Given the prompt is:
      """
      Inline prompt text.
      """
    And the prompt template is "templates/my_template.txt"
    When I run the evaluation
    Then the response should contain "hello"
