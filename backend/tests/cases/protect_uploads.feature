Feature: Interruptions never leave half a scan behind

  Scenario: The other computer goes silent during an upload
    Given I have a case with a T1 scan
    When a T1 upload goes silent halfway
    Then I am told "The upload didn't finish. Check your connection, then try again."
    And the earlier scan and its files are still there

  Scenario Outline: The server stops while a scan is being replaced
    Given I have a case with a T1 scan
    When I add a different T1 scan and the server stops <moment>
    Then the T1 row shows the <scan> scan and its picture
    And after the daily cleanup only that scan's files are kept

    Examples:
      | moment                     | scan    |
      | before the file is checked | earlier |
      | before the files are saved | earlier |
      | after the files are saved  | earlier |
      | after the record is saved  | new     |

  Scenario: The cleanup runs during an upload
    Given I have a case with a T1 scan
    When the daily cleanup runs while another scan is uploading
    Then the upload still works

  Scenario: The database can't be reached during the cleanup
    Given I have a case with a T1 scan
    When the daily cleanup runs while Postgres is down
    Then the earlier scan and its files are still there
