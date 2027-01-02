Feature: Replace, remove or stop a scan

  Scenario: Replace a scan
    Given I have a case with a T1 scan
    When I add a different T1 scan
    Then the T1 row shows the new scan and its picture
    And only the new scan's files are kept

  Scenario: The replacement can't be used
    Given I have a case with a T1 scan
    When I replace it with a damaged file
    Then I am told "This file looks damaged or incomplete. Export it again, or choose another."
    And the earlier scan and its files are still there

  Scenario: Remove a scan
    Given I have a case with a T1 scan
    When I remove the T1 scan
    Then the case has no scans and no files

  Scenario: Remove a scan that is already gone
    Given I have a case with a T1 scan
    When I remove the T1 scan
    And I remove the T1 scan
    Then the case has no scans and no files

  Scenario: A case whose only scan was removed is not blank again
    Given I have a case with a T1 scan
    When I remove the T1 scan
    And I press New case
    Then a new case is made

  Scenario Outline: Remove from a case that is no longer a draft
    Given I have a case with a T1 scan
    And the case became <status> in another tab
    When I try to remove the T1 scan
    Then I am told "<message>"
    And the earlier scan and its files are still there

    Examples:
      | status    | message                                                                       |
      | analyzing | This case is already being analyzed, so its scans can't change.               |
      | done      | This case has already been analyzed. Create a new case to use different scans. |
      | failed    | To use different scans in this case, choose Change scans first.               |
      | cancelled | To use different scans in this case, choose Change scans first.               |

  Scenario: Stop a first upload
    Given I have a blank case
    When I stop a T1 upload halfway
    Then the case has no scans and no files

  Scenario: Stop a replacement
    Given I have a case with a T1 scan
    When I stop a T1 upload halfway
    Then the earlier scan and its files are still there

  Scenario: Stop while the scan is being checked
    Given I have a blank case
    When I stop a T1 upload while it is being checked
    Then the case has no scans and no files

  Scenario: The database can't be reached
    Given Postgres is down
    When I try to remove the T1 scan
    Then I am told "We couldn't remove this scan. Please try again."
