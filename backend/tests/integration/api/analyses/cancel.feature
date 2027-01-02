Feature: Cancel an analysis

  Background:
    Given release 3 is in use
    And I have a case with four good scans

  Scenario: Cancel while the case waits
    Given I pressed Start analysis
    When I cancel the analysis
    Then the case is cancelled
    And the steps are cancelled, cancelled, cancelled and cancelled
    And no job is left
    And the outline worker has nothing to do

  Scenario: Cancel while a model is running
    Given I pressed Start analysis
    When the outline worker does its next job and I cancel meanwhile
    And I open it again later
    Then the case is cancelled
    And the steps are done, cancelled, cancelled and cancelled
    And no job is left
    And no outline is kept

  Scenario: Cancel after the tumor was found
    Given I pressed Start analysis
    When the outline worker does its next job
    And I cancel the analysis
    Then the case is cancelled
    And the steps are done, done, cancelled and cancelled
    And no job is left
    And the outline and its size are kept

  Scenario: The analysis finished first
    Given I pressed Start analysis
    And the model outlines nothing
    When the outline worker does its next job
    And I cancel the analysis
    Then the case is done, with no tumor region detected
    And the steps are done, done, skipped and done

  Scenario: The result is being saved at the moment I cancel
    Given I pressed Start analysis
    And the model outlines nothing
    When I cancel while the worker is saving
    Then the case is done, with no tumor region detected
    And the steps are done, done, skipped and done
    And no job is left

  Scenario: The outline is being saved at the moment I cancel
    Given I pressed Start analysis
    When I cancel while the worker is saving
    Then the case is cancelled
    And the steps are done, done, cancelled and cancelled
    And no job is left
    And the outline and its size are kept

  Scenario: The result arrives at the moment I cancel
    Given I pressed Start analysis
    And the model outlines nothing
    When the worker wants to save while I am cancelling
    Then the case is cancelled
    And the steps are done, cancelled, cancelled and cancelled
    And no job is left

  Scenario: The outline arrives at the moment I cancel
    Given I pressed Start analysis
    When the worker wants to save while I am cancelling
    Then the case is cancelled
    And the steps are done, cancelled, cancelled and cancelled
    And no job is left
    And no outline is kept

  Scenario: Cancel twice, such as after a lost reply
    Given I pressed Start analysis
    When I cancel the analysis
    And I cancel the analysis
    Then the case is cancelled
    And both replies are the same

  Scenario: Cancel from two tabs at the same moment
    Given I pressed Start analysis
    When I cancel in two tabs at the same moment
    Then the case is cancelled
    And both replies are the same

  Scenario: A draft has nothing to cancel
    When I cancel the analysis
    Then I am told "There is no analysis to cancel."

  Scenario: The case was deleted in another tab
    When I delete the case
    And I cancel the analysis
    Then I am told "We couldn't find this case. It may have been deleted."

  Scenario: The database can't be reached
    Given Postgres is down
    When I cancel the analysis
    Then I am told "We couldn't cancel the analysis. Please try again."

  Scenario: Delete a cancelled case
    Given I pressed Start analysis
    When the outline worker does its next job
    And I cancel the analysis
    And I delete the case
    Then nothing about it is left

  Scenario: Cancel and delete while a model is running
    Given I pressed Start analysis
    When the outline worker does its next job and I cancel and delete meanwhile
    Then no record and no file of it is left
