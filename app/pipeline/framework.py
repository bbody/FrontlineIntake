"""DSM-5-TR diagnostic framework: criteria and rules per diagnosis (from Intake.ipynb)."""

DSM_DIAGNOSTIC_FRAMEWORK = {
    "Generalized Anxiety Disorder": {
        "framework": "DSM-5-TR",
    
        "criteria": {
            "A": {
                "name": "Excessive anxiety and worry",
                "clinical": (
                    "Excessive anxiety and apprehension concerning "
                    "multiple events, activities or areas of life. "
                    "The extent of the worry is disproportionate "
                    "to the circumstances or anticipated outcomes."
                ),
                "temporal": (
                    "Occurs on a majority of days over a period "
                    "of at least six months."
                ),
            },
    
            "B": {
                "name": "Difficulty controlling worry",
                "clinical": (
                    "Difficulty managing, limiting or disengaging "
                    "from the excessive worry."
                ),
                "temporal": None,
            },
    
            "C1": {
                "name": "Restlessness",
                "clinical": (
                    "Physical or psychological restlessness, "
                    "heightened arousal or feeling on edge, "
                    "associated with the anxiety and worry."
                ),
                "temporal": None,
            },
    
            "C2": {
                "name": "Fatigue",
                "clinical": (
                    "Becoming tired easily in association "
                    "with the anxiety and worry."
                ),
                "temporal": None,
            },
    
            "C3": {
                "name": "Cognitive difficulties",
                "clinical": (
                    "Difficulty sustaining attention or episodes "
                    "of the mind going blank, associated with "
                    "the anxiety and worry."
                ),
                "temporal": None,
            },
    
            "C4": {
                "name": "Irritability",
                "clinical": (
                    "Increased irritability associated with "
                    "the anxiety and worry."
                ),
                "temporal": None,
            },
    
            "C5": {
                "name": "Muscle tension",
                "clinical": (
                    "Muscular tightness or tension associated "
                    "with the anxiety and worry."
                ),
                "temporal": None,
            },
    
            "C6": {
                "name": "Sleep disturbance",
                "clinical": (
                    "Difficulty initiating or maintaining sleep, "
                    "or restless and unrefreshing sleep, "
                    "associated with the anxiety and worry."
                ),
                "temporal": None,
            },
    
            "C_temporal": {
                "name": "Persistence of associated symptoms",
                "clinical": (
                    "At least some of the associated symptoms "
                    "described in C1 through C6 accompany "
                    "the anxiety and worry."
                ),
                "temporal": (
                    "At least some associated symptoms have "
                    "been present on a majority of days during "
                    "the preceding six months. Not every "
                    "associated symptom must individually "
                    "satisfy this persistence requirement."
                ),
            },
    
            "C_child": {
                "name": "Childhood symptom threshold eligibility",
                "clinical": (
                    "The patient is a child for whom the reduced "
                    "associated symptom threshold applies. "
                    "Only one associated symptom is required "
                    "in children, compared with three in adults. "
                    "Do not assume childhood status when the "
                    "patient's age or developmental stage is unknown."
                ),
                "temporal": None,
            },
    
            "D": {
                "name": "Clinically significant distress or impairment",
                "clinical": (
                    "The anxiety, worry or associated physical "
                    "symptoms cause substantial distress or "
                    "interfere with occupational, social or "
                    "other important areas of functioning."
                ),
                "temporal": None,
            },
    
            "E": {
                "name": "Medical and substance exclusions",
                "clinical": (
                    "The anxiety-related disturbance does not "
                    "result from the physiological effects of "
                    "a substance, medication or another "
                    "medical condition."
                ),
                "temporal": None,
            },
    
            "F": {
                "name": "Other psychiatric disorder exclusions",
                "clinical": (
                    "The anxiety-related disturbance is not "
                    "better explained by another mental disorder. "
                    "Consider whether the worry is specifically "
                    "associated with panic attacks, social evaluation, "
                    "obsessions, separation, traumatic experiences, "
                    "body image, illness-related concerns, "
                    "delusional beliefs or another psychiatric "
                    "presentation. The presence of another mental "
                    "disorder does not automatically exclude "
                    "co-occurring generalized anxiety disorder."
                ),
                "temporal": None,
            },
        },
    
        "rules": {
            "C_symptom_count": {
                "name": "Associated anxiety symptom count",
    
                "rule": {
                    "any_of": [
                        {
                            "at_least": {
                                "count": 3,
                                "criteria": [
                                    "C1", "C2", "C3",
                                    "C4", "C5", "C6",
                                ],
                            },
                        },
                        {
                            "all_of": [
                                "C_child",
                                {
                                    "at_least": {
                                        "count": 1,
                                        "criteria": [
                                            "C1", "C2", "C3",
                                            "C4", "C5", "C6",
                                        ],
                                    },
                                },
                            ],
                        },
                    ],
                },
            },
    
            "C": {
                "name": "Associated anxiety symptom requirements",
    
                "rule": {
                    "all_of": [
                        "C_symptom_count",
                        "C_temporal",
                    ],
                },
            },
    
            "diagnosis": {
                "name": "Generalized Anxiety Disorder",
    
                "rule": {
                    "all_of": [
                        "A",
                        "B",
                        "C",
                        "D",
                        "E",
                        "F",
                    ],
                },
            },
        },
    },
    "Adjustment Disorder": {
        "framework": "DSM-5-TR",
    
        "criteria": {
            "A": {
                "name": "Emotional or behavioural response to a stressor",
                "clinical": (
                    "Development of emotional or behavioural symptoms "
                    "in response to one or more identifiable stressors. "
                    "The symptoms must be related to the stressor, "
                    "rather than merely occurring in its presence."
                ),
                "temporal": (
                    "Symptoms develop within three months of the "
                    "onset of the identifiable stressor."
                ),
            },
    
            "B1": {
                "name": "Disproportionate distress",
                "clinical": (
                    "Substantial emotional distress that exceeds "
                    "what would reasonably be expected given the "
                    "nature, severity and intensity of the stressor. "
                    "Consider the individual's circumstances, external "
                    "context and relevant cultural influences."
                ),
                "temporal": None,
            },
    
            "B2": {
                "name": "Clinically significant functional impairment",
                "clinical": (
                    "The stress-related symptoms substantially "
                    "interfere with occupational, social or other "
                    "important areas of functioning."
                ),
                "temporal": None,
            },
    
            "C": {
                "name": "Other mental disorder exclusions",
                "clinical": (
                    "The stress-related presentation does not fulfil "
                    "the diagnostic requirements of another mental "
                    "disorder and is not solely a worsening of an "
                    "existing mental disorder. Insufficient information "
                    "to establish another disorder does not itself "
                    "establish this exclusion."
                ),
                "temporal": None,
            },
    
            "D": {
                "name": "Bereavement and prolonged grief exclusions",
                "clinical": (
                    "The presentation is not a normal grief response "
                    "following bereavement and is not more appropriately "
                    "explained by prolonged grief disorder."
                ),
                "temporal": None,
            },
    
            "E": {
                "name": "Persistence following stressor resolution",
                "clinical": (
                    "The course of the symptoms is compatible with "
                    "the presence or resolution of the precipitating "
                    "stressor and its consequences. Symptoms may "
                    "continue while the stressor or its consequences "
                    "remain ongoing."
                ),
                "temporal": (
                    "Following resolution of the stressor and its "
                    "consequences, symptoms must not continue for "
                    "longer than six additional months. This limit "
                    "does not apply while the stressor or its "
                    "consequences remain ongoing. If the stressor's "
                    "resolution or the subsequent symptom course "
                    "is unknown, the temporal requirement remains "
                    "unresolved."
                ),
            },
        },
    
        "rules": {
            "B": {
                "name": "Clinical significance requirements",
    
                "rule": {
                    "any_of": [
                        "B1",
                        "B2",
                    ],
                },
            },
    
            "diagnosis": {
                "name": "Adjustment Disorder",
    
                "rule": {
                    "all_of": [
                        "A",
                        "B",
                        "C",
                        "D",
                        "E",
                    ],
                },
            },
        },
    },
    "Persistent Depressive Disorder": {
        "framework": "DSM-5-TR",
    
        "criteria": {
            "A": {
                "name": "Persistent depressed mood",
                "clinical": (
                    "Depressed mood reported by the patient or "
                    "observed by others. Irritable mood may qualify "
                    "in children and adolescents."
                ),
                "temporal": (
                    "Present for most of the day on a majority of days "
                    "over at least two years in adults, or at least "
                    "one year in children and adolescents."
                ),
            },
    
            "B1": {
                "name": "Appetite disturbance",
                "clinical": (
                    "Reduced appetite or excessive eating."
                ),
                "temporal": (
                    "Present during periods of depressed mood."
                ),
            },
    
            "B2": {
                "name": "Sleep disturbance",
                "clinical": (
                    "Difficulty sleeping or excessive sleep."
                ),
                "temporal": (
                    "Present during periods of depressed mood."
                ),
            },
    
            "B3": {
                "name": "Fatigue or low energy",
                "clinical": (
                    "Reduced energy or persistent tiredness."
                ),
                "temporal": (
                    "Present during periods of depressed mood."
                ),
            },
    
            "B4": {
                "name": "Low self-esteem",
                "clinical": (
                    "Negative evaluation of one's own worth, "
                    "abilities or personal value."
                ),
                "temporal": (
                    "Present during periods of depressed mood."
                ),
            },
    
            "B5": {
                "name": "Cognitive difficulties",
                "clinical": (
                    "Difficulty maintaining concentration "
                    "or making decisions."
                ),
                "temporal": (
                    "Present during periods of depressed mood."
                ),
            },
    
            "B6": {
                "name": "Hopelessness",
                "clinical": (
                    "Feelings of hopelessness or negative "
                    "expectations about the future."
                ),
                "temporal": (
                    "Present during periods of depressed mood."
                ),
            },
    
            "C": {
                "name": "Continuity of depressive symptoms",
                "clinical": (
                    "Persistence of the depressive symptom pattern "
                    "described in Criterion A and Criterion B, "
                    "without prolonged symptom-free intervals."
                ),
                "temporal": (
                    "Throughout the qualifying two-year period "
                    "in adults, or one-year period in children "
                    "and adolescents, there has been no interval "
                    "longer than two months without the qualifying "
                    "symptom pattern."
                ),
            },
    
            # Criterion D is a clarification rather than
            # an independently required clinical finding.
            # Major depressive disorder may be present
            # throughout the qualifying period.
    
            "E": {
                "name": "Mania and hypomania exclusion",
                "clinical": (
                    "Absence of any qualifying manic "
                    "or hypomanic episode."
                ),
                "temporal": (
                    "Across the patient's lifetime."
                ),
            },
    
            "F": {
                "name": "Psychiatric exclusions",
                "clinical": (
                    "The depressive disturbance is not better "
                    "accounted for by persistent schizoaffective "
                    "disorder, schizophrenia, delusional disorder "
                    "or another schizophrenia-spectrum or "
                    "psychotic disorder."
                ),
                "temporal": None,
            },
    
            "G": {
                "name": "Medical and substance exclusions",
                "clinical": (
                    "The depressive symptoms do not result from "
                    "the physiological effects of a substance, "
                    "medication or another medical condition."
                ),
                "temporal": None,
            },
    
            "H": {
                "name": "Clinically significant distress or impairment",
                "clinical": (
                    "The symptoms produce substantial distress "
                    "or impairment in occupational, social or "
                    "other important areas of functioning."
                ),
                "temporal": None,
            },
        },
    
        "rules": {
            "B": {
                "name": "Associated depressive symptom requirements",
    
                "rule": {
                    "at_least": {
                        "count": 2,
                        "criteria": [
                            "B1",
                            "B2",
                            "B3",
                            "B4",
                            "B5",
                            "B6",
                        ],
                    },
                },
            },
    
            "diagnosis": {
                "name": "Persistent Depressive Disorder",
    
                "rule": {
                    "all_of": [
                        "A",
                        "B",
                        "C",
                        "E",
                        "F",
                        "G",
                        "H",
                    ],
                },
            },
        },
    },
    "Major Depressive Disorder": {
        "framework": "DSM-5-TR",

        "criteria": {
            "A1": {
                "name": "Depressed mood",
                "clinical": (
                    "Depressed mood reported by the patient or "
                    "observed by others. Irritability may qualify "
                    "in children and adolescents."
                ),
                "temporal": (
                    "Most of the day, nearly every day."
                ),
            },

            "A2": {
                "name": "Diminished interest or pleasure",
                "clinical": (
                    "Marked reduction in interest or enjoyment "
                    "across all or almost all activities."
                ),
                "temporal": (
                    "Most of the day, nearly every day."
                ),
            },

            "A3": {
                "name": "Appetite or weight changes",
                "clinical": (
                    "Significant unintended weight loss or gain, "
                    "or increased or decreased appetite. In children, "
                    "failure to gain expected weight may qualify."
                ),
                "temporal": (
                    "Appetite changes occur nearly every day. "
                    "Significant weight change may be indicated by "
                    "a change exceeding 5% of body weight in one month."
                ),
            },

            "A4": {
                "name": "Sleep disturbance",
                "clinical": (
                    "Insomnia or hypersomnia."
                ),
                "temporal": "Nearly every day.",
            },

            "A5": {
                "name": "Psychomotor agitation or retardation",
                "clinical": (
                    "Increased or decreased psychomotor activity "
                    "observable by others, rather than solely "
                    "subjectively experienced."
                ),
                "temporal": "Nearly every day.",
            },

            "A6": {
                "name": "Fatigue or loss of energy",
                "clinical": (
                    "Fatigue or reduced energy."
                ),
                "temporal": "Nearly every day.",
            },

            "A7": {
                "name": "Worthlessness or excessive guilt",
                "clinical": (
                    "Feelings of worthlessness or excessive or "
                    "inappropriate guilt, potentially of delusional "
                    "intensity. Guilt solely about being ill does "
                    "not qualify."
                ),
                "temporal": "Nearly every day.",
            },

            "A8": {
                "name": "Cognitive difficulties",
                "clinical": (
                    "Reduced ability to think, concentrate or make "
                    "decisions, either self-reported or observed."
                ),
                "temporal": "Nearly every day.",
            },

            "A9": {
                "name": "Death-related or suicidal thoughts and behaviour",
                "clinical": (
                    "Thoughts of death beyond fear of dying, suicidal "
                    "ideation, a specific suicide plan or an attempt."
                ),
                "temporal": (
                    "Thoughts of death or suicidal ideation without "
                    "a specific plan must be recurrent. A specific "
                    "plan or attempt does not require recurrence."
                ),
            },

            "B": {
                "name": "Clinically significant distress or impairment",
                "clinical": (
                    "The depressive symptoms cause clinically "
                    "significant distress or impairment in important "
                    "areas of functioning."
                ),
                "temporal": None,
            },

            "C": {
                "name": "Medical and substance exclusions",
                "clinical": (
                    "The depressive episode is not physiologically "
                    "attributable to substances, medications or "
                    "another medical condition."
                ),
                "temporal": None,
            },

            "D": {
                "name": "Psychiatric exclusions",
                "clinical": (
                    "At least one major depressive episode is not "
                    "better accounted for by schizoaffective disorder "
                    "and does not occur superimposed on schizophrenia, "
                    "schizophreniform disorder, delusional disorder "
                    "or other schizophrenia-spectrum or psychotic "
                    "disorders."
                ),
                "temporal": None,
            },

            "E": {
                "name": "Mania and hypomania exclusion",
                "clinical": (
                    "Absence of a qualifying manic or hypomanic "
                    "episode. Episodes entirely attributable to "
                    "substances or another medical condition are "
                    "exceptions."
                ),
                "temporal": "Across the patient's lifetime.",
            },
        },

        "rules": {
            "A": {
                "name": "Depressive symptom requirements",
                "rule": {
                    "within_period": {
                        "duration": 14,
                        "unit": "days",

                        "rule": {
                            "all_of": [
                                {
                                    "at_least": {
                                        "count": 5,
                                        "criteria": [
                                            "A1", "A2", "A3",
                                            "A4", "A5", "A6",
                                            "A7", "A8", "A9",
                                        ],
                                    },
                                },
                                {
                                    "any_of": [
                                        "A1",
                                        "A2",
                                    ],
                                },
                            ],
                        },

                        "qualifications": [
                            "Qualifying symptoms must represent "
                            "a change from previous functioning.",

                            "Symptoms clearly attributable to "
                            "another medical condition must "
                            "not be counted.",
                        ],
                    },
                },
            },

            "major_depressive_episode": {
                "name": "Major depressive episode",

                "rule": {
                    "all_of": ["A", "B", "C"],
                },
            },

            "diagnosis": {
                "name": "Major Depressive Disorder",

                "rule": {
                    "all_of": [
                        "major_depressive_episode",
                        "D",
                        "E",
                    ],
                },
            },
        },
    },
}

DSM_DIAGNOSTIC_FRAMEWORK["Bipolar II Disorder"] = {
    "framework": "DSM-5-TR",

    "criteria": {
        # Major depressive episode

        "A1": {
            "name": "Depressed mood",
            "clinical": (
                "Depressed mood reported by the patient or "
                "observed by others. Irritability may qualify "
                "in children and adolescents."
            ),
            "temporal": (
                "Most of the day, nearly every day during "
                "a current or previous depressive episode."
            ),
        },

        "A2": {
            "name": "Diminished interest or pleasure",
            "clinical": (
                "Marked reduction in interest or enjoyment "
                "across all or almost all activities."
            ),
            "temporal": (
                "Most of the day, nearly every day during "
                "a current or previous depressive episode."
            ),
        },

        "A3": {
            "name": "Appetite or weight changes",
            "clinical": (
                "Significant unintended weight loss or gain, "
                "or increased or decreased appetite. In children, "
                "failure to gain expected weight may qualify."
            ),
            "temporal": (
                "Appetite changes occur nearly every day. "
                "Significant weight change may be indicated by "
                "a change exceeding 5% of body weight in one month."
            ),
        },

        "A4": {
            "name": "Sleep disturbance",
            "clinical": "Insomnia or hypersomnia.",
            "temporal": (
                "Nearly every day during a current or "
                "previous depressive episode."
            ),
        },

        "A5": {
            "name": "Psychomotor agitation or retardation",
            "clinical": (
                "Increased or decreased psychomotor activity "
                "observable by others, rather than solely "
                "subjectively experienced."
            ),
            "temporal": (
                "Nearly every day during a current or "
                "previous depressive episode."
            ),
        },

        "A6": {
            "name": "Fatigue or loss of energy",
            "clinical": "Fatigue or reduced energy.",
            "temporal": (
                "Nearly every day during a current or "
                "previous depressive episode."
            ),
        },

        "A7": {
            "name": "Worthlessness or excessive guilt",
            "clinical": (
                "Feelings of worthlessness or excessive or "
                "inappropriate guilt, potentially of delusional "
                "intensity. Guilt solely about being ill does "
                "not qualify."
            ),
            "temporal": (
                "Nearly every day during a current or "
                "previous depressive episode."
            ),
        },

        "A8": {
            "name": "Cognitive difficulties",
            "clinical": (
                "Reduced ability to think, concentrate or make "
                "decisions, either self-reported or observed."
            ),
            "temporal": (
                "Nearly every day during a current or "
                "previous depressive episode."
            ),
        },

        "A9": {
            "name": "Death-related or suicidal thoughts and behaviour",
            "clinical": (
                "Thoughts of death beyond fear of dying, suicidal "
                "ideation, a specific suicide plan or an attempt."
            ),
            "temporal": (
                "Thoughts of death or suicidal ideation without "
                "a specific plan must be recurrent. A specific "
                "plan or attempt does not require recurrence."
            ),
        },

        "B": {
            "name": "Depressive distress or impairment",
            "clinical": (
                "The depressive symptoms cause clinically "
                "significant distress or impairment in important "
                "areas of functioning."
            ),
            "temporal": None,
        },

        "C": {
            "name": "Depressive episode medical and substance exclusions",
            "clinical": (
                "The depressive episode is not physiologically "
                "attributable to substances, medications or "
                "another medical condition."
            ),
            "temporal": None,
        },

        # Hypomanic episode

        "H_A": {
            "name": "Hypomanic mood and activation",
            "clinical": (
                "A distinct period of persistently abnormal "
                "elevated, expansive or irritable mood, accompanied "
                "by abnormally increased energy or activity."
            ),
            "temporal": (
                "At least four consecutive days, present for "
                "most of the day on nearly every day."
            ),
        },

        "H_A_elevated": {
            "name": "Elevated or expansive mood",
            "clinical": (
                "Abnormally elevated or expansive mood is present, "
                "rather than the mood disturbance consisting "
                "solely of irritability."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B1": {
            "name": "Inflated self-esteem or grandiosity",
            "clinical": (
                "Uncharacteristically inflated confidence, "
                "self-esteem or beliefs about one's abilities, "
                "importance or status."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B2": {
            "name": "Reduced need for sleep",
            "clinical": (
                "Needing substantially less sleep than usual "
                "while continuing to feel rested or energetic. "
                "Distinguish reduced need for sleep from insomnia "
                "accompanied by fatigue."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B3": {
            "name": "Increased speech",
            "clinical": (
                "Uncharacteristically increased talkativeness "
                "or a compelling pressure to continue speaking."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B4": {
            "name": "Accelerated thinking",
            "clinical": (
                "Rapidly changing ideas or a subjective experience "
                "of unusually accelerated or racing thoughts."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B5": {
            "name": "Distractibility",
            "clinical": (
                "Unusually frequent diversion of attention "
                "towards irrelevant or unimportant stimuli."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B6": {
            "name": "Increased activity or agitation",
            "clinical": (
                "Uncharacteristically increased goal-directed "
                "activity in social, occupational, academic or "
                "sexual settings, or increased psychomotor activity."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B7": {
            "name": "Risk-taking behaviour",
            "clinical": (
                "Excessive engagement in activities associated "
                "with substantial potential adverse consequences, "
                "such as reckless spending, sexual behaviour "
                "or financial decisions."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_B_shared": {
            "name": "Co-occurrence of hypomanic symptoms",
            "clinical": (
                "The qualifying associated symptoms are present "
                "to a significant degree and represent a noticeable "
                "change from the patient's usual behaviour."
            ),
            "temporal": (
                "At least three associated symptoms occur during "
                "the same period of abnormal mood and increased "
                "energy or activity, or at least four when "
                "the mood disturbance consists solely of irritability. "
                "Symptoms from unrelated episodes must not be combined."
            ),
        },

        "H_C": {
            "name": "Change in functioning",
            "clinical": (
                "The episode involves a clear change in functioning "
                "that differs from the patient's usual functioning "
                "when not experiencing the episode."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_D": {
            "name": "Observable mood and functioning changes",
            "clinical": (
                "The changes in mood and functioning are "
                "observable by other people."
            ),
            "temporal": (
                "During the candidate hypomanic episode."
            ),
        },

        "H_E": {
            "name": "Hypomanic episode severity",
            "clinical": (
                "The episode does not cause marked social or "
                "occupational impairment, does not require "
                "hospitalisation because of its severity, and "
                "does not involve psychotic features."
            ),
            "temporal": (
                "Throughout the candidate hypomanic episode."
            ),
        },

        "H_F": {
            "name": "Hypomanic episode medical and substance exclusions",
            "clinical": (
                "The episode is not attributable to the "
                "physiological effects of substances, medication "
                "or another treatment. A complete hypomanic "
                "syndrome emerging during antidepressant treatment "
                "may qualify if it persists beyond the treatment's "
                "physiological effects. Isolated treatment-related "
                "activation symptoms are insufficient. Consider "
                "medical causes as alternative explanations."
            ),
            "temporal": None,
        },

        # Bipolar II disorder requirements

        "BDII_B": {
            "name": "Lifetime mania exclusion",
            "clinical": (
                "The patient has never experienced a qualifying "
                "manic episode. Absence of a reported manic episode "
                "does not establish this exclusion."
            ),
            "temporal": "Across the patient's lifetime.",
        },

        "BDII_C": {
            "name": "Psychiatric exclusions",
            "clinical": (
                "At least one qualifying hypomanic episode and "
                "one qualifying major depressive episode are not "
                "better accounted for by schizoaffective disorder "
                "and do not occur superimposed on schizophrenia, "
                "schizophreniform disorder, delusional disorder "
                "or another schizophrenia-spectrum or psychotic "
                "disorder."
            ),
            "temporal": None,
        },

        "BDII_D": {
            "name": "Clinically significant distress or impairment",
            "clinical": (
                "Depressive symptoms or the unpredictability of "
                "alternation between depressive and hypomanic "
                "periods causes clinically significant distress "
                "or impairment in social, occupational or other "
                "important areas of functioning."
            ),
            "temporal": None,
        },
    },

    "rules": {
        "A": {
            "name": "Depressive symptom requirements",
            "rule": {
                "within_period": {
                    "duration": 14,
                    "unit": "days",

                    "rule": {
                        "all_of": [
                            {
                                "at_least": {
                                    "count": 5,
                                    "criteria": [
                                        "A1", "A2", "A3",
                                        "A4", "A5", "A6",
                                        "A7", "A8", "A9",
                                    ],
                                },
                            },
                            {
                                "any_of": ["A1", "A2"],
                            },
                        ],
                    },

                    "qualifications": [
                        "Qualifying symptoms must represent "
                        "a change from previous functioning.",

                        "Symptoms clearly attributable to "
                        "another medical condition must "
                        "not be counted.",
                    ],
                },
            },
        },

        "major_depressive_episode": {
            "name": "Major depressive episode",
            "rule": {
                "all_of": ["A", "B", "C"],
            },
        },

        "H_B_count": {
            "name": "Hypomanic symptom count",
            "rule": {
                "any_of": [
                    {
                        "at_least": {
                            "count": 4,
                            "criteria": [
                                "H_B1", "H_B2", "H_B3",
                                "H_B4", "H_B5", "H_B6",
                                "H_B7",
                            ],
                        },
                    },
                    {
                        "all_of": [
                            "H_A_elevated",
                            {
                                "at_least": {
                                    "count": 3,
                                    "criteria": [
                                        "H_B1", "H_B2", "H_B3",
                                        "H_B4", "H_B5", "H_B6",
                                        "H_B7",
                                    ],
                                },
                            },
                        ],
                    },
                ],
            },
        },

        "H_B": {
            "name": "Hypomanic symptom requirements",
            "rule": {
                "all_of": [
                    "H_B_count",
                    "H_B_shared",
                ],
            },
        },

        "hypomanic_episode": {
            "name": "Hypomanic episode",
            "rule": {
                "all_of": [
                    "H_A",
                    "H_B",
                    "H_C",
                    "H_D",
                    "H_E",
                    "H_F",
                ],
            },
        },

        "BDII_A": {
            "name": "Required mood episodes",
            "rule": {
                "all_of": [
                    "major_depressive_episode",
                    "hypomanic_episode",
                ],
            },
        },

        "diagnosis": {
            "name": "Bipolar II Disorder",
            "rule": {
                "all_of": [
                    "BDII_A",
                    "BDII_B",
                    "BDII_C",
                    "BDII_D",
                ],
            },
        },
    },
}

DSM_DIAGNOSTIC_FRAMEWORK["Bipolar I Disorder"] = {
    "framework": "DSM-5-TR",

    "criteria": {
        "M_A": {
            "name": "Manic mood and activation",
            "clinical": (
                "A distinct period of persistently abnormal "
                "elevated, expansive or irritable mood, accompanied "
                "by abnormally increased energy or activity."
            ),
            "temporal": (
                "At least seven days, present for most of the day "
                "on nearly every day. A shorter duration qualifies "
                "if hospitalisation is necessary because "
                "of the episode."
            ),
        },

        "M_A_elevated": {
            "name": "Elevated or expansive mood",
            "clinical": (
                "Abnormally elevated or expansive mood is present, "
                "rather than the mood disturbance consisting "
                "solely of irritability."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B1": {
            "name": "Inflated self-esteem or grandiosity",
            "clinical": (
                "Uncharacteristically inflated confidence, "
                "self-esteem or beliefs about one's abilities, "
                "importance or status."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B2": {
            "name": "Reduced need for sleep",
            "clinical": (
                "Needing substantially less sleep than usual "
                "while continuing to feel rested or energetic. "
                "Distinguish reduced need for sleep from insomnia "
                "accompanied by fatigue."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B3": {
            "name": "Increased speech",
            "clinical": (
                "Uncharacteristically increased talkativeness "
                "or a compelling pressure to continue speaking."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B4": {
            "name": "Accelerated thinking",
            "clinical": (
                "Rapidly changing ideas or a subjective experience "
                "of unusually accelerated or racing thoughts."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B5": {
            "name": "Distractibility",
            "clinical": (
                "Unusually frequent diversion of attention "
                "towards irrelevant or unimportant stimuli."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B6": {
            "name": "Increased activity or agitation",
            "clinical": (
                "Uncharacteristically increased goal-directed "
                "activity in social, occupational, academic or "
                "sexual settings, or increased psychomotor activity."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B7": {
            "name": "Risk-taking behaviour",
            "clinical": (
                "Excessive engagement in activities associated "
                "with substantial potential adverse consequences, "
                "such as reckless spending, sexual behaviour "
                "or financial decisions."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_B_shared": {
            "name": "Co-occurrence of manic symptoms",
            "clinical": (
                "The qualifying associated symptoms are present "
                "to a significant degree and represent a noticeable "
                "change from the patient's usual behaviour."
            ),
            "temporal": (
                "At least three associated symptoms occur during "
                "the same period of abnormal mood and increased "
                "energy or activity, or at least four when "
                "the mood disturbance consists solely of irritability. "
                "Symptoms from unrelated episodes must not be combined."
            ),
        },

        "M_C": {
            "name": "Manic episode severity",
            "clinical": (
                "The episode causes marked social or occupational "
                "impairment, requires hospitalisation to prevent "
                "harm, or involves psychotic features. At least "
                "one of these severity indicators must be established."
            ),
            "temporal": (
                "During the candidate manic episode."
            ),
        },

        "M_D": {
            "name": "Medical and substance exclusions",
            "clinical": (
                "The manic episode is not attributable to the "
                "physiological effects of substances, medication, "
                "another treatment or another medical condition. "
                "A complete manic syndrome emerging during "
                "antidepressant treatment may qualify if it "
                "persists beyond the treatment's physiological "
                "effects."
            ),
            "temporal": None,
        },

        "BDI_B": {
            "name": "Psychiatric exclusions",
            "clinical": (
                "At least one qualifying manic episode is not "
                "better accounted for by schizoaffective disorder "
                "and does not occur superimposed on schizophrenia, "
                "schizophreniform disorder, delusional disorder "
                "or another schizophrenia-spectrum or psychotic "
                "disorder."
            ),
            "temporal": None,
        },
    },

    "rules": {
        "M_B_count": {
            "name": "Manic symptom count",
            "rule": {
                "any_of": [
                    {
                        "at_least": {
                            "count": 4,
                            "criteria": [
                                "M_B1", "M_B2", "M_B3",
                                "M_B4", "M_B5", "M_B6",
                                "M_B7",
                            ],
                        },
                    },
                    {
                        "all_of": [
                            "M_A_elevated",
                            {
                                "at_least": {
                                    "count": 3,
                                    "criteria": [
                                        "M_B1", "M_B2", "M_B3",
                                        "M_B4", "M_B5", "M_B6",
                                        "M_B7",
                                    ],
                                },
                            },
                        ],
                    },
                ],
            },
        },

        "M_B": {
            "name": "Manic symptom requirements",
            "rule": {
                "all_of": [
                    "M_B_count",
                    "M_B_shared",
                ],
            },
        },

        "manic_episode": {
            "name": "Manic episode",
            "rule": {
                "all_of": [
                    "M_A",
                    "M_B",
                    "M_C",
                    "M_D",
                ],
            },
        },

        "diagnosis": {
            "name": "Bipolar I Disorder",
            "rule": {
                "all_of": [
                    "manic_episode",
                    "BDI_B",
                ],
            },
        },
    },
}

DSM_DIAGNOSTIC_FRAMEWORK[
    "Major Depressive Disorder with Psychotic Features"
] = {
    "framework": "DSM-5-TR",

    "criteria": {
        "A1": {
            "name": "Depressed mood",
            "clinical": (
                "Depressed mood reported by the patient or "
                "observed by others. Irritability may qualify "
                "in children and adolescents."
            ),
            "temporal": (
                "Most of the day, nearly every day."
            ),
        },

        "A2": {
            "name": "Diminished interest or pleasure",
            "clinical": (
                "Marked reduction in interest or enjoyment "
                "across all or almost all activities."
            ),
            "temporal": (
                "Most of the day, nearly every day."
            ),
        },

        "A3": {
            "name": "Appetite or weight changes",
            "clinical": (
                "Significant unintended weight loss or gain, "
                "or increased or decreased appetite. In children, "
                "failure to gain expected weight may qualify."
            ),
            "temporal": (
                "Appetite changes occur nearly every day. "
                "Significant weight change may be indicated by "
                "a change exceeding 5% of body weight in one month."
            ),
        },

        "A4": {
            "name": "Sleep disturbance",
            "clinical": (
                "Insomnia or hypersomnia."
            ),
            "temporal": "Nearly every day.",
        },

        "A5": {
            "name": "Psychomotor agitation or retardation",
            "clinical": (
                "Increased or decreased psychomotor activity "
                "observable by others, rather than solely "
                "subjectively experienced."
            ),
            "temporal": "Nearly every day.",
        },

        "A6": {
            "name": "Fatigue or loss of energy",
            "clinical": (
                "Fatigue or reduced energy."
            ),
            "temporal": "Nearly every day.",
        },

        "A7": {
            "name": "Worthlessness or excessive guilt",
            "clinical": (
                "Feelings of worthlessness or excessive or "
                "inappropriate guilt, potentially of delusional "
                "intensity. Guilt solely about being ill does "
                "not qualify."
            ),
            "temporal": "Nearly every day.",
        },

        "A8": {
            "name": "Cognitive difficulties",
            "clinical": (
                "Reduced ability to think, concentrate or make "
                "decisions, either self-reported or observed."
            ),
            "temporal": "Nearly every day.",
        },

        "A9": {
            "name": "Death-related or suicidal thoughts and behaviour",
            "clinical": (
                "Thoughts of death beyond fear of dying, suicidal "
                "ideation, a specific suicide plan or an attempt."
            ),
            "temporal": (
                "Thoughts of death or suicidal ideation without "
                "a specific plan must be recurrent. A specific "
                "plan or attempt does not require recurrence."
            ),
        },

        "B": {
            "name": "Clinically significant distress or impairment",
            "clinical": (
                "The depressive symptoms cause clinically "
                "significant distress or impairment in important "
                "areas of functioning."
            ),
            "temporal": None,
        },

        "C": {
            "name": "Medical and substance exclusions",
            "clinical": (
                "The depressive episode is not physiologically "
                "attributable to substances, medications or "
                "another medical condition."
            ),
            "temporal": None,
        },

        "D": {
            "name": "Psychiatric exclusions",
            "clinical": (
                "At least one major depressive episode is not "
                "better accounted for by schizoaffective disorder "
                "and does not occur superimposed on schizophrenia, "
                "schizophreniform disorder, delusional disorder "
                "or other schizophrenia-spectrum or psychotic "
                "disorders."
            ),
            "temporal": None,
        },

        "E": {
            "name": "Mania and hypomania exclusion",
            "clinical": (
                "Absence of a qualifying manic or hypomanic "
                "episode. Episodes entirely attributable to "
                "substances or another medical condition are "
                "exceptions."
            ),
            "temporal": "Across the patient's lifetime.",
        },

        # Psychotic features

        "P1": {
            "name": "Delusions",
            "clinical": (
                "The patient experiences firmly held beliefs "
                "that are resistant to conflicting evidence "
                "and are not adequately explained by their "
                "cultural or social context. Distinguish "
                "delusions from excessive guilt, negative "
                "self-evaluation, intrusive thoughts, overvalued "
                "ideas and plausible concerns. Delusional "
                "content may be congruent or incongruent "
                "with depressive mood."
            ),
            "temporal": (
                "Present during the qualifying current major "
                "depressive episode, or the most recent episode "
                "if the disorder is currently in remission."
            ),
        },

        "P2": {
            "name": "Hallucinations",
            "clinical": (
                "The patient experiences perception-like "
                "phenomena without a corresponding external "
                "stimulus. Distinguish hallucinations from "
                "intrusive thoughts, ordinary internal dialogue, "
                "imagination and misinterpretation of actual "
                "stimuli. Hallucinations may be congruent or "
                "incongruent with depressive mood."
            ),
            "temporal": (
                "Present during the qualifying current major "
                "depressive episode, or the most recent episode "
                "if the disorder is currently in remission."
            ),
        },
    },

    "rules": {
        "A": {
            "name": "Depressive symptom requirements",
            "rule": {
                "within_period": {
                    "duration": 14,
                    "unit": "days",

                    "rule": {
                        "all_of": [
                            {
                                "at_least": {
                                    "count": 5,
                                    "criteria": [
                                        "A1", "A2", "A3",
                                        "A4", "A5", "A6",
                                        "A7", "A8", "A9",
                                    ],
                                },
                            },
                            {
                                "any_of": [
                                    "A1",
                                    "A2",
                                ],
                            },
                        ],
                    },

                    "qualifications": [
                        "Qualifying symptoms must represent "
                        "a change from previous functioning.",

                        "Symptoms clearly attributable to "
                        "another medical condition must "
                        "not be counted.",
                    ],
                },
            },
        },

        "major_depressive_episode": {
            "name": "Major depressive episode",
            "rule": {
                "all_of": ["A", "B", "C"],
            },
        },

        "major_depressive_disorder": {
            "name": "Major Depressive Disorder",
            "rule": {
                "all_of": [
                    "major_depressive_episode",
                    "D",
                    "E",
                ],
            },
        },

        "psychotic_features": {
            "name": "Psychotic feature requirements",
            "rule": {
                "any_of": [
                    "P1",
                    "P2",
                ],
            },
        },

        "diagnosis": {
            "name": "Major Depressive Disorder with Psychotic Features",
            "rule": {
                "all_of": [
                    "major_depressive_disorder",
                    "psychotic_features",
                ],
            },
        },
    },
}
