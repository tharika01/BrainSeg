Feature: Rename a case

  Scenario Outline: Renaming works at every status
    Given I have a case that is <status>
    When I rename it to "Class demo"
    Then it is called "Class demo"
    And it is still <status>

    Examples:
      | status    |
      | draft     |
      | analyzing |
      | done      |
      | failed    |
      | cancelled |

  Scenario: A renamed case is no longer blank
    Given I have a blank case
    When I rename it to "Class demo"
    And I press New case
    Then a new case is made

  Scenario: Saving the same name leaves a blank case blank
    Given I have a blank case
    When I save the name it already has
    And I press New case
    Then the same case opens

  Scenario: The reason for refusing a name
    Given I have a blank case
    When I rename it to nothing
    Then I am told "Type a name for this case."
    And it keeps its old name

  Scenario: Two tabs rename the same case
    Given I have a blank case
    When I rename it to "First tab"
    And I rename it to "Second tab"
    Then it is called "Second tab"
