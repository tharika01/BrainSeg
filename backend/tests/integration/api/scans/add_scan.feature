Feature: Add a scan

  Scenario: A good file
    Given I have a blank case
    When I add a T1 scan
    Then the T1 row shows our file name and a picture
    And T1 with contrast, T2 and FLAIR are still missing

  Scenario: All four scans
    Given I have a blank case
    When I add all four scans at the same time
    Then no scan is missing
    And the list shows 4 scans and the picture of the T1 scan

  Scenario: The file can't be used
    Given I have a blank case
    When I add a file that isn't a scan
    Then I am told "We can't read this file as a scan. Choose a .nii or .nii.gz file."
    And the case has no scans and no files

  Scenario: One bad file among four
    Given I have a blank case
    When I add three good scans and a damaged one at the same time
    Then only the damaged one is missing

  Scenario Outline: The case stops being a draft during the upload
    Given I have a blank case
    When the case becomes <status> while I add a T1 scan
    Then I am told "<message>"
    And the case has no scans and no files

    Examples:
      | status    | message                                                                       |
      | analyzing | This case is already being analyzed, so its scans can't change.               |
      | done      | This case has already been analyzed. Create a new case to use different scans. |
      | failed    | To use different scans in this case, choose Change scans first.               |
      | cancelled | To use different scans in this case, choose Change scans first.               |

  Scenario: The case is deleted during the upload
    When I add a T1 scan to a case that no longer exists
    Then I am told "We couldn't find this case. It may have been deleted."
    And no files are left

  Scenario: A case with a scan is no longer blank
    Given I have a blank case
    When I add a T1 scan
    And I press New case
    Then a new case is made

  Scenario: The database can't be reached
    Given Postgres is down
    When I add a T1 scan to a case that no longer exists
    Then I am told "We couldn't save this scan. Please try again."

  Scenario: The disk is full
    Given I have a blank case
    And the disk is full
    When I add a T1 scan
    Then I am told "We couldn't save this scan. Please try again."
    And the case has no scans and no files
