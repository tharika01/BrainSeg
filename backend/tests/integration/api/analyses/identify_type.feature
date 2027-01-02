Feature: Identify the type and explain the result

  Background:
    Given release 3 is in use
    And I have a case with four good scans
    And I pressed Start analysis
    And a 6 ml outline was found

  Scenario Outline: Both models agree and are sure enough
    Given Radiomics is 90% sure of <type>
    And DenseNet-121 is 80% sure of <type>
    When the type worker does its next job
    And I open it again later
    Then the steps are done, done, done and done
    And the result is <type>, 80% confident
    And the explanation is "We found an area that looks like a tumor. Its pattern on the four scans is most like <words>."
    And the list shows <type>
    And no job is left

    Examples:
      | type              | words                |
      | glioblastoma      | a glioblastoma       |
      | astrocytoma       | an astrocytoma       |
      | oligodendroglioma | an oligodendroglioma |

  Scenario: The models disagree
    Given Radiomics is 90% sure of glioblastoma
    And DenseNet-121 is 90% sure of astrocytoma
    When the type worker does its next job
    And I open it again later
    Then the steps are done, done, done and done
    And the result is uncertain, because of models_disagree
    And the explanation is "We found an area that looks like a tumor, about 6 ml in size. Our two models each point to a different type, so we aren't naming one."
    And the list shows uncertain

  Scenario: The models aren't sure enough
    Given Radiomics is 90% sure of astrocytoma
    And DenseNet-121 is 60% sure of astrocytoma
    When the type worker does its next job
    And I open it again later
    Then the result is uncertain, because of not_sure_enough
    And the explanation is "We found an area that looks like a tumor, about 6 ml in size. Our two models point to the same type, but they aren't sure enough, so we aren't naming it."

  Scenario: The tumor is too small
    Given Radiomics is 90% sure of glioblastoma
    And DenseNet-121 is 90% sure of glioblastoma
    And the release's size limit is 8.3 ml
    When the type worker does its next job
    And I open it again later
    Then the result is uncertain, because of too_small
    And the explanation is "We found an area that looks like a tumor, about 6 ml in size. That's smaller than any tumor our models learned from, so we can't trust them to name its type."
    And the page can say the outline is 6 ml and the limit 8.3 ml

  Scenario: I watch while the models run
    When the type worker does its next job and I look at the case meanwhile
    Then the steps were done, done, running and waiting
    And no model's answer is shown yet

  Scenario: Another release comes into use while the case waits
    When release 4 comes into use
    And the type worker does its next job
    And I open it again later
    Then release 3 was used and is named

  Scenario Outline: A file can't be used any more
    Given the <file> is <problem>
    When the type worker does its next job
    And I open it again later
    Then the case has failed
    And the steps are done, done, failed and skipped
    And no job is left

    Examples:
      | file    | problem                 |
      | outline | missing                 |
      | outline | cut off                 |
      | outline | replaced by another one |
      | T2 scan | missing                 |

  Scenario: A model fails once, then works
    Given Radiomics fails 1 time
    When the type worker does every job it can
    And I open it again later
    Then the steps are done, done, done and done

  Scenario: A model fails on every try
    Given Radiomics fails 3 times
    When the type worker does every job it can
    And I open it again later
    Then the case has failed
    And the steps are done, done, failed and skipped
    And no job is left
