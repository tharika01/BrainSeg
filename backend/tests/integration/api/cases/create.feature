Feature: Create a case and open it

  Scenario: New case, when there is no blank one
    When I press New case
    Then a new case is made
    And it is a draft named after its ID
    And all four scans are still missing

  Scenario: New case, when a blank one exists
    Given I have a blank case
    When I press New case
    Then the same case opens
    And I have 1 case

  Scenario: The case is created but the reply is lost
    Given I pressed New case but the reply never arrived
    When I try again
    Then the case from the first try opens
    And I have 1 case

  Scenario: Leaving and coming back
    Given I have a blank case
    When I open it again later
    Then the same case opens

  Scenario: Once a case has been used, New case makes another
    Given I have a case I have already used
    When I press New case
    Then a new case is made
    And I have 2 cases

  Scenario: The database can't be reached
    Given Postgres is down
    When I press New case
    Then I am told "We couldn't create your case. Please try again."

  Scenario: The case was deleted
    When I open a case that no longer exists
    Then I am told "We couldn't find this case. It may have been deleted."
