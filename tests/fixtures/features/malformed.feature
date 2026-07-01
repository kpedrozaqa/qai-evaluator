Feature: Malformed file for parse-error test
  This file contains invalid Gherkin syntax on purpose.

  Scenario: Missing step keywords
    the prompt is lacking Given/When/Then
    response check without keyword
