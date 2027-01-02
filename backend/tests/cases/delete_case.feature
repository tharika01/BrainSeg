Feature: Delete a case

  Scenario Outline: Delete a case that isn't being analyzed
    Given I have a case with a T1 scan
    And the case became <status> in another tab
    When I delete the case
    Then the case is gone, with its scans and files

    Examples:
      | status    |
      | draft     |
      | done      |
      | failed    |
      | cancelled |

  Scenario: Delete a case that is being analyzed
    Given I have a case with a T1 scan
    And the case became analyzing in another tab
    When I try to delete the case
    Then I am told "This case is being analyzed. Cancel the analysis first, then delete it."
    And the earlier scan and its files are still there

  Scenario: An analysis starts at the same moment
    Given I have a case with a T1 scan
    When I try to delete the case while an analysis is starting
    Then I am told "This case is being analyzed. Cancel the analysis first, then delete it."
    And the earlier scan and its files are still there

  Scenario: The case was already deleted in another tab
    Given I have a case with a T1 scan
    When I delete the case
    And I try to delete the case
    Then I am told "We couldn't find this case. It may have been deleted."

  Scenario: Delete the blank case
    Given I have a blank case
    When I delete the case
    And I press New case
    Then a new case is made

  Scenario: Delete a case while another tab is uploading to it
    Given I have a case with a T1 scan
    When I delete the case while a T2 scan is uploading
    Then I am told "We couldn't find this case. It may have been deleted."
    And the case is gone, with its scans and files

  Scenario: A file can't be deleted
    Given I have a case with a T1 scan
    When I delete the case but its files can't be deleted yet
    Then the daily cleanup deletes them

  Scenario: The database can't be reached
    Given Postgres is down
    When I try to delete the case
    Then I am told "We couldn't delete this case. Please try again."
