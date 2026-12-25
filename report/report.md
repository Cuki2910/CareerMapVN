<div class="title">

VinUniversity

DATA2010 Data Science Programming

Phase 2 Final Report and Code

# CareerMapVN

<p class="subtitle">Mapping Data and Data-Related Roles in Vietnam</p>

**Group 3**

| Member | Student ID |
|---|---|
| Le Huy Dung (team leader) | V202502721 |
| Nguyen Tien Khoi Nguyen | V202502936 |
| Dang Tuan Kiet | V202502041 |
| Bui Duy Linh | V202502323 |
| Phan Minh Duc | V202502556 |

Submitted 25 December 2026

Project repository: [github.com/Cuki2910/CareerMapVN](https://github.com/Cuki2910/CareerMapVN)

Exploratory notebook: [github.com/longlinh123456/dsp_project](https://github.com/longlinh123456/dsp_project)

</div>

<!-- toc -->

<div class="pb"></div>

## 1. Introduction and data acquisition

### Project motivation and objectives

If you want to work with data in Vietnam, it is hard to know where to start: which fields are hiring, which skills to learn first, and what salary to expect. Job ads hold a lot of the answers, but they are spread over thousands of pages, and the same job can show up under different Vietnamese and English titles. In CareerMapVN we collected these ads, picked out the ones that need data skills, and looked at three things: where the jobs are, which skills each field asks for, and how advertised pay changes with experience.

### Project dataset and relevant variables

Our data comes from two places. The first is VietJobs, a public dataset of 48,092 job ads from July to October 2025, with 18 fields for each ad. Its authors collected public TopCV pages with Crawl4AI, then used GPT-4o and Gemini 2.5 to turn the text into structured fields (Pham Dinh et al., 2026; VinNLP, 2026).

The second is our own crawl of TopCV from November 2026, saved in the same format as VietJobs. The crawler finds job pages, extracts predefined fields, and saves its progress.<sup>[1](#sources), [2](#sources)</sup> We ended up with 3,386 rows covering 3,347 different ads. Table 1 lists the fields we use and their purpose.

**Table 1.** Dataset fields used in this project.

| Purpose | Fields |
|---|---|
| Identify relevant roles | job_title, description, category |
| Compare skill mentions | technical_skills, requirements_text, description |
| Group or model postings | location, country, category, experience_required |
| Define advertised pay | salary, salary_min, salary_max, salary_avg |

### Data limitations

Both sources come from TopCV, so our results describe the job market reflected through that site, not the whole Vietnamese job market. Moreover, the 2026 crawl is smaller, comes from a different collection and extraction process, and has a different job mix, so any gap cannot be separated from a real market change. The two crawls were also about a year apart, so a difference between them does not prove that the market changed. After cleaning (discussed in Section 2), we have 38,787 different ads, but only 69.1% of them give a salary range we can use, since many employers just state a salary of "Thoả thuận" (negotiable). Only the VietJobs ads have a job category, so our own crawl is left out of the category analysis in Section 4.

## 2. Shared data preparation, code and pilot

### Early exploration with BERTopic

A major concern of the team when starting the project is the number of data or data-related job advertisements in the VietJobs dataset. If the number of ads is too low, the reliability of later analyses would be significantly decreased. Therefore, the team used topic modelling with BERTopic as a first look at the job domain distribution of the dataset. We concatenated the title, description and technical skills of each ad, tokenized the text with underthesea, then used the F2LLM model to embed the text before feeding both the texts and embeddings to BERTopic. BERTopic outputted 1,561 topics, the largest related to accounting with 1,279 ads and classified 9,671 ads (20.1%) as outliers. The 30 topics most closely related with the keyword “data” (according to the keyword search feature of BERTopic) only consisted of 439 ads, prompting the team to obtain more data job ads via additional crawling. Performing the same analysis on the additional crawled dataset yielded another 565 data-related ads, which, combined with the original ads, results in a total of over 1,000 ads. We determine this to be a sufficient sample for analysis.

### Main analysis pipeline

We start by cleaning the text, parsing salary and experience into numerical format, and matching each location to a province. Some employers post the same ad several times. In that case we keep one copy, combine all locations mentioned in copies and take the median salary, thereby removing 12,691 repeated rows. Next, a preliminary keyword filter picks out every ad whose title or text mentions data work or a concrete data skill, such as SQL, Power BI or Google Analytics. We started with a list of common data job titles, tools and skills in both English and Vietnamese. Later by hand-checking random ads that this first list rejected, we added phrases it had missed back to the filter. We kept this filter loose on purpose, because all it does is decide which ads the language model in the later step reads. Table 2 shows how many ads are left after each step.

**Table 2.** Number of ads after each step of data preparation.

| Stage | Postings |
|---|---:|
| Combined raw rows | 51,478 |
| Different ads left after cleaning and deduplication | 38,787 |
| Candidates from title or skill rules | 3,756 |
| Rejected ads that we also labelled (two random samples) | 591 |
| Retained as Tier A | 546 |
| Retained as Tier B | 2,122 |

The language model sorts each ad into one of three groups. Tier A is a data job, such as data analyst, data engineer, data scientist or business analyst. Tier B is any other job that asks for at least one concrete data skill, for example, a marketer who uses Google Analytics. Everything else is labelled none and excluded from analysis; for instance, basic office software and data entry do not count as data skills. We only used a single language model to ensure consistent labeling. The labels are saved to prevent unnecessary API calls. Finally, we check each ad against a list of 55 skills, with English and Vietnamese spellings, to see which ones it mentions in order to serve analysis in Section 4.<sup>[3](#sources)</sup>

### Working pilot

Our working pilot is a command-line program that runs the whole project from start to finish. Setting up once with "make setup", the command "make report" does three things. It rebuilds the data tables from VietJobs and our saved crawl, runs the five analysis notebooks, which redraw our charts, and turns the report text into the final PDF.<sup>[4](#sources), [5](#sources)</sup>

### Label validation

The keyword filter is not perfect, so we checked what it misses. We took 300 random ads that it had rejected and labelled them. Eight of them (2.7%) turned out to be data-related, all in Tier B. If this frequency holds for all 34,740 rejected ads, the filter finds about 74% of all data-related ads (95% confidence interval: 60% to 85%), prematurely excluding approximately 930 ads. So our Tier B count is a lower bound, as we probably missed about a quarter to a third of Tier B ads, mostly in marketing and operations. None of the missed ads we found were data jobs, so the Tier A count is less affected.

We also compare the model's labels with labels made by people. We picked 150 ads: 40 the model classified as Tier A, 50 as Tier B, 30 as none, and 30 from the rejected postings. Two team members labeled the tier, the role and the company industry of each ad. The sheets we prepared do not show the model's labels.<sup>[6](#sources)</sup>

To compare the two people and the model with each other, we use Cohen's κ. It measures how often two labellers agree beyond what is expected by chance. For the ads where both people chose the same tier, we also check how often the model was right. The final scores are below.<sup>[7](#sources)</sup>

**Human–human and model–human Cohen’s κ:** between the two people, κ is 0.85 for tier, 0.81 for role and 0.36 for industry. Between the model and each person, it is 0.85 and 0.89 for tier, 0.82 and 0.90 for role, and 0.32 and 0.79 for industry.

**Model precision, recall and tier accuracy:** on the 135 ads where both people chose the same tier, the model has a precision of 0.99 and a recall of 1.00 for finding data-related ads, and a tier accuracy of 0.96.

**Confusion matrix and analysis of disagreements:** the model chose the right tier for 130 of the 135 ads (31 in Tier A, 47 in Tier B and 52 labelled none). It put 4 Tier B ads in Tier A and 1 unrelated ad in Tier B, and it did not miss any data-related ad.

The two people also often disagreed on industry (κ of 0.36), which means industry cannot be easily inferred from the information provided in the dataset. Therefore, results involving the industry feature (Section 4 in particular) is only tentative and should be read with care.

## 3. Research question 1 — Geographic distribution of data jobs

### Introduction

Where are the data jobs in Vietnam, and which roles does each city hire for? This information is of great importance to students deciding where to look for a job or an internship. To answer it, we use the province, country, tier and role of each ad.

### Approach

We first exclude overseas jobs. Then, we count the number of mentions of each province across all ads (an ad that lists several provinces counts once for each province). Then we compare data jobs (Tier A) with other jobs that need data skills (Tier B) in Hanoi, Ho Chi Minh City and the rest of the country.<sup>[8](#sources)</sup>

### Analysis and results

We have 2,582 ads in Vietnam, 530 in Tier A and 2,052 in Tier B, which give 2,653 mentions across 28 provinces. Hanoi alone comprises 56.5% of the mentions (1,500) while Ho Chi Minh City accounts for 34.2% (907), together making up the vast majority of mentions. For Tier A, the share is even higher, at 93.8%. Da Nang comes third with only 59 mentions (2.2%). Figure 1 shows the top ten provinces, and Figure 2 shows how each data role is split between the cities.

### Visualization

<figure><img src="../outputs/01_job_distribution/top10_provinces.png" alt="Top 10 provinces by number of mentions, for data jobs (Tier A) and data-related jobs (Tier B)."><figcaption><strong>Figure 1.</strong> Top 10 provinces by number of mentions, for data jobs (Tier A) and data-related jobs (Tier B). Labels give the total and its share of all 2,653 mentions.</figcaption></figure>

<figure><img src="../outputs/01_job_distribution/core_roles_by_location.png" alt="Where each data role is hired."><figcaption><strong>Figure 2.</strong> Where each data role (Tier A) is hired: share of its mentions by city. The number after n = is the number of mentions.</figcaption></figure>

### Discussion

Hanoi is clearly the main place for technical roles, with 77.5% of the Data Engineer, 76.8% of Business Analyst and 70.7% of Data Science / ML / AI mentions. Data Analyst / BI is spread more evenly, with 57.3% in Hanoi and 36.5% in Ho Chi Minh City. The role also makes up almost half of the Tier A mentions in Ho Chi Minh City (70 of 144). It is no surprise that the two cities lead, but the gap is large: only 34 of the 545 Tier A mentions are anywhere else. For a student, this means that a dedicated data job is hard to find outside Hanoi and Ho Chi Minh City.

There are some limitations to this analysis. The location is the one written in the ad, which may not be where the person will work. Finally, the other provinces have too few Tier A mentions for us to make meaningful observations.

## 4. Research question 2 — Skills by job category

### Introduction

Students usually look for jobs by category, such as marketing or finance. So for each category, we ask how common data-related jobs are, and which data skills they demand. We use the category and tier of each ad, and the skills it mentions.

### Approach

Only the VietJobs ads have a category, so we do not use data from our own crawl here. Excluding overseas jobs, there are 35,316 ads, of which 2,163 are data-related. For each category, we compute the proportion of data-related ads in all ads, and the proportion of ads demanding each skill in all data-related ads. For skills, we only show the 8 categories with at least 30 data-related ads. We also leave out plain Excel, Google Sheets and generic "data analysis" mentions, because they are too general to classify into categories.<sup>[9](#sources)</sup>

### Analysis and results

Overall, 6.1% of the VietJobs ads are data-related, and 68% of those are in IT or marketing. IT comes first: 31.6% of its ads are data-related, compared with 17.3% in marketing, 3.9% in finance and 3.8% in HR and administration. If we only count data jobs (Tier A), IT is even further ahead, with 9.59% against 1.11% in marketing and 0.89% in finance.

### Visualization

<figure><img src="../outputs/03_skills_by_category/skills_by_category_heatmap.png" alt="Percentage of data-related ads that name each skill, by job category (VietJobs ads in Vietnam)."><figcaption><strong>Figure 3.</strong> Percentage of data-related ads that name each skill, by job category (VietJobs ads in Vietnam). The number after n= is the number of data-related ads in that category.</figcaption></figure>

### Discussion

Each field asks for different skills. IT ads mostly want SQL (63%), Python (25%) and NoSQL (24%). In marketing it is Google Analytics (39%), generative AI tools (16%) and A/B testing (10%), and in finance it is advanced Excel (38%), SQL (20%) and Power BI (18%). Marketing has the most data-related ads (997, against 465 in IT), but only 64 of them are actual data jobs; the rest are marketing jobs that need a data tool. So a student who wants a data job should look at IT first, while a marketing student can start with Google Analytics.

As for limitations, the real share for marketing is probably higher than we show, because 5 of the 35 marketing ads in our check of rejected ads turned out to be data-related. These numbers also come from one source and one period, and we only count a skill when the ad explicitly names it.

## 5. Research question 3 — Experience and advertised salary

### Introduction

Does the link between experience and pay remain after accounting for role, city, industry, collection period and number of skills?

### Approach

We predict the middle of the advertised monthly salary range in million VND. We only keep ads in Vietnam that give both ends of the range and the required experience. That removes 1,014 of the 2,582 ads, which is 39% of them. We then fit five linear regression (OLS) models. Model 1 uses only years of experience. Model 2 adds role, region, industry, crawl period and number of skills. Model 3 is the same as Model 2 but predicts the logarithm of salary. Model 4 adds a feature: experience squared; and Model 5 lets the effect of experience differ between Tier A and Tier B. To compare them we use 10-fold cross-validation: we split the data into ten parts and predict each part with a model trained on the other nine. All errors are in million VND per month. Salaries vary more in ads that ask for more experience, so we use robust (HC3) standard errors.<sup>[10](#sources)</sup>

### Analysis and results

The sample has 231 Tier A and 1,337 Tier B ads, with a median salary of 15 million VND per month. In Model 1, each extra year of required experience correlates with an extra 5.16 million VND more per month, and experience alone explains 39.3% of the variation in salary. In Model 2 the figure is still 4.77 million VND (95% confidence interval: 4.32 to 5.22). So the correlation is not caused by the fact that jobs requiring a large amount of experience are often in better-paid roles or cities. Figure 4 shows the distribution of the ads and the Model 1 best-fit line.

<figure><img src="../outputs/04_salary/model1_regression_plot.png" alt="Advertised salary and required experience for the 1,568 ads."><figcaption><strong>Figure 4.</strong> Advertised salary and required experience for the 1,568 ads. The red line is Model 1, and the shaded band is its 95% confidence interval. Horizontal jitter is added to points to reduce overlapping.</figcaption></figure>

**Table 3.** Performance of the five salary models in 10-fold cross-validation (1,568 ads). MAE and RMSE are in million VND per month, and lower is better. R² is the share of the variation in salary that a model explains, and higher is better. We use Model 2.

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Model 1: experience only | 5.26 | 7.91 | 0.391 |
| Model 2: linear | 4.96 | 7.54 | 0.446 |
| Model 3: log | 5.11 | 7.84 | 0.401 |
| Model 4: experience squared | 4.95 | 7.54 | 0.446 |
| Model 5: interaction | 4.96 | 7.53 | 0.448 |

**Table 4.** Selected Model 2 effects on advertised salary (million VND per month). Model 2 also includes role, industry and ads listing several regions.

| Factor | Effect | 95% CI |
|---|---:|---:|
| Each extra year of experience | +4.77 | 4.32 to 5.22 |
| Each extra skill listed | +0.51 | 0.09 to 0.92 |
| Ho Chi Minh City vs Hanoi | −1.29 | −2.23 to −0.36 |
| Other provinces vs Hanoi | −1.69 | −3.21 to −0.18 |
| 2026 crawl vs VietJobs | +0.06 | −1.62 to 1.74 |

### Discussion

We chose Model 2. Its predictions are off by 4.96 million VND per month on average, compared with 5.26 for Model 1. Models 4 and 5 do about as well (4.95 and 4.96), but their extra terms are not statistically significant (p = 0.21 and p = 0.06), so they add complexity without a real gain. Model 3 does slightly worse (5.11). For model 2, we added a wide range of variables to determine whether there are additional factors affecting the advertised salary. Results show that factors overlap very little (highest VIF: 1.65). A Type II ANOVA, which tests each factor with the others already in the model, shows that role (p < 0.001), number of skills (p < 0.001), industry (p = 0.006) and region (p = 0.009) are significant. Crawl period is not significant (p = 0.93), but we keep it to account for the two collection periods.

According to Table 4, experience is the biggest indicator of advertised salary, so there is definitely a link between experience and salary. However, this does not mean that other factors do not affect salary; skills and job locations also have a measurable impact on advertised salary.

As for limitations of this analysis, firstly, the observations only reflect patterns in job ads, not a guarantee that one person will get a raise with increased experience. Industry is also the least complete factor in the model. We do not know the company's industry for 551 of the 1,568 ads (35%), so Model 2 puts them in one "unknown" group and only partly measures the impact of industry on salary.

## 6. Conclusion and lifecycle reflection

### Conclusion

By combining VietJobs with our own TopCV crawl, we found 2,668 data-related ads among 38,787 different ads: 546 data jobs and 2,122 other jobs that ask for a data skill. For a student, the main message is simple. The jobs are in two cities, with Hanoi and Ho Chi Minh City taking 90.7% of the mentions in Vietnam. The skill to learn depends on the field: SQL and Python for IT, Google Analytics for marketing, and advanced Excel, SQL and Power BI for finance. Experience also goes with higher pay: each extra year an ad asks for comes with almost 5 million VND more per month.

There are limits to what we can infer from our analyses. Our ads come from one website crawled in two different periods, and the keyword filter misses about a quarter of the data-related ones. The labels come from a language model. They match our hand labels well for tier and role but less reliably for industry, and we only checked 150 ads. About 39% of the ads in Vietnam give no usable salary, so our pay results only describe employers who publish it, and what a person is finally paid can differ from the ad. An ad with several locations is also counted once in each of them.

The project could be extended in three ways. First, repeating the crawl every few months and adding other job sites would show how demand changes and whether our results hold outside TopCV. Second, having the language model read more of the ads that the keyword filter rejects, starting with marketing, would find some of the data-related ads we miss now. Third, labelling more ads by hand, especially for industry, would let us compare skills and pay between industries with more confidence.

### Data Science Life Cycle

**Table 5.** How the project followed each phase of the Data Science Life Cycle.

| Phase | Evidence and outcomes |
|---|---|
| Problem definition | Define data-related roles and ask three questions: where the jobs are, which skills each job category asks for, and how advertised salary changes with experience. |
| Data acquisition | Pinned VietJobs download and team TopCV crawl. |
| Data preparation | Normalized descriptions, locations, experience and salary; merged reposts. |
| Exploration and modelling | Explored BERTopic, then labelled candidates and ran role, skill and salary analyses. |
| Evaluation | Checked 300 rejected ads, labelled 150 ads by hand (tier accuracy of 0.96 where both people agreed) and compared five salary models with 10-fold cross-validation. |
| Communication and reproducibility | Notebooks, charts and a Streamlit dashboard (careermapvn.streamlit.app). The dashboard has a map of Vietnam, skill comparisons, a salary estimate and Career Match, which compares the skills in a CV with the skills each role asks for. |

### Use of AI

We used AI in two ways: as a tool while building the project, and as part of the method.

**As a tool.** We used Claude to help write the data pipeline, the first version of the dashboard, the pipeline documentation and a first notebook on skills by job category. Of the 52 commits in our repository, 20 credit Claude as co-author. We later rewrote the category notebook, redesigned the dashboard and widened the keyword filter. We also used Claude to plan the work, check this report against the repository and draft parts of the Label validation section and this section. We made the main decisions ourselves. At first we had three ways of finding data-related jobs: Duc’s title and skill patterns, Dung’s skill dictionary, and Kiet’s keyword filter followed by a language model. We settled on Kiet’s method and its Tier A/B definition because it was the most robust. Our other decisions include dropping BERTopic and choosing Model 2 for salary.

**As part of the method.** One language model labelled 4,347 ads by tier, role and industry. We checked 150 of them against labels made by two team members, and tier accuracy was 0.96 where both people agreed. Language models also turned the pages from our own crawl into structured fields.

<div class="pb"></div>

## Team contribution statement

Team leader: Le Huy Dung (V202502721)

**Table 6.** Team members and assigned roles.

| Member | Role and responsibilities |
|---|---|
| Dang Tuan Kiet | Data Engineering |
| Bui Duy Linh | Data Engineering |
| Phan Minh Duc | Data Analysis |
| Le Huy Dung | Data Analysis |
| Nguyen Tien Khoi Nguyen | Deliverables Lead |

## Individual reflections

<div class="reflection">

### Individual reflection 1: Le Huy Dung (V202502721)

**Role and assigned responsibilities.** I was the team leader and a data analyst. I planned our work, hosted team meetings, and took charge of the second research question.

**Specific contribution and evidence.** I did an early exploration of VietJobs and wrote the notebook on skills by job category (376cb23). I moved both to our final dataset (686eda0), added charts (4ad892a), and brought our findings into the redesigned dashboard (2cbe465).

**Challenge and how I handled it.** Duc, Kiet and I had each built a different way to find data-related jobs, so our results could not be compared directly. Mine was a dictionary of data skills. When we compared the three, we chose Kiet's because it was the most robust, so I dropped mine and rewrote my notebooks.

**Technical and teamwork learning.** I learned to use regular expressions on messy skill lists, and to normalise Vietnamese text first, because the same word can be stored in two different Unicode forms. As a leader, I learned that when there are many solutions to one shared problem, namely, how we categorize data-related jobs, we have to sit down and critically evaluate options to find the one most suitable to our project.

**What I would improve next time.** We planned to agree on what counts as a data job in the first week, but we only settled it in December. Next time, I would fix that definition and one dataset before anyone starts the analysis, so nobody has to redo their work.

</div>

<div class="reflection">

### Individual reflection 2: Nguyen Tien Khoi Nguyen (V202502936)

**Role and assigned responsibilities.** I was in charge of the report and the presentation slides. I also labelled job ads by hand so our data engineer could test the model.

**Specific contribution and evidence.** Linh and I labelled the same job ads separately, then compared our answers. I also put together the report and the slides from the team's results. The evidence is my label file, the report and the slides.

**Challenge and how I handled it.** Some ads were hard to label because the title sounded like a data job but the task did not. I have done some research about it to decide on those ads. The numbers also keep changing during the report so I need to keep updating which helps to match the latest result.

**Technical and teamwork learning.** I learnt about kappa, what it measures and also how to label ads. I also learnt how to explain technical result to turn into simple words which make the reader feels easy to understand from doing the slides and reports.

**What I would improve next time.** I will try to fix the final data and numbers before writing so I do not need to keep updating the results. Also trying to improve my writing to make the report more interesting and understandable for readers.

</div>

<div class="reflection">

### Individual reflection 3: Dang Tuan Kiet (V202502041)

**Role and assigned responsibilities.** I was the team's data engineer. I built the crawler, the data pipeline and the dashboard we deployed for the bonus.

**Specific contribution and evidence.** I crawled 3,386 TopCV pages (87b20ff) and wrote the pipeline that merges them with VietJobs into 38,787 ads and labels 2,668 as data-related (4ddb89d). I set up the blind validation and the hand-off table. I built the Streamlit dashboard (15af5a6), deployed it at careermapvn.streamlit.app and tested it against the notebooks. I made 33 of the team's 52 commits. Finally, I chose the design and reviewed it, link: [subframe design](https://app.subframe.com/a762307bb17c/canvas/fdad6228-09b1-4d84-b2f2-e5cc14c11dad/edit).

**Challenge and how I handled it.** I had built crawlers and deployed apps before, so those went smoothly. The harder problems came later. One free LLM provider put 17% of its Tier B labels on ads with no data skill, so I moved to a single model and cached its labels. The crawl kept growing during analysis, so I froze the analysed ads as a list of ids.

**Technical and teamwork learning.** I learned that duplicates, units and missing values change results, and that pinned inputs make them reproducible. Three of us had built different ways to find data jobs; we compared them and chose one. A hand-off table and data dictionary saved more time than chat.

**What I would improve next time.** We should have agreed label definitions before annotating (first-pass tier k was 0.62) and frozen one dataset version earlier.

</div>

<div class="reflection">

### Individual reflection 4: Bui Duy Linh (V202502323)

**Role and assigned responsibilities.** I was assigned to the data engineer role. I did the initial exploration of the dataset, handled manual labeling, and reviewed the report.

**Specific contribution and evidence.** For the initial exploration of the dataset, I coded the entire exploratory notebook with BERTopic (seen in the dsp_project repository). For manual labeling, I saw that directly adding labels to a CSV file would be very inconvenient, reducing label accuracy and speed. Therefore, I made a Label Studio template to aid with manual annotation, allowing the annotation of 150 samples in 2 hours. Finally, I reviewed two versions of the report, finding and resolving five major issues.

**Challenge and how I handled it.** The biggest challenge I encountered was the computational demand of the initial exploratory notebook. Running the entire notebook took 15-20 minutes, which greatly slowed down analysis. To solve this problem, I decided to implement caching of the expensive tokenization and embedding steps.

**Technical and teamwork learning.** I learned a great deal of new techniques: topic modeling, caching, and annotation tools, which will all be useful in later projects. As for teamwork, I learned to eventually settle on a method when solving problems in analysis instead of spending lots of time continually seeking better ones.

**What I would improve next time.** We should have defined the overall plans for the analysis more concretely at the beginning to avoid wasting time rewriting scripts to adapt to changes in the dataset.

</div>

<div class="reflection">

### Individual reflection 5: Phan Minh Duc (V202502556)

**Role and assigned responsibilities.** I was the data analyst, and I took charge of 2 questions: “Where are data jobs located” and “How does experience predict salary”

**Specific contribution and evidence.** Ignoring previous commits done on old outdated datasets, I wrote the script (5a0f31c) to analyze and visualize where data jobs are concentrated.

Then, I wrote the script (50ced22) answering “how does experience predict salary?”

I tested 5 different models: Linear, Multiple Linear, Log-linear, Quadratic Multiple Linear, and Interaction (see if change in salary for core data jobs is steeper or not).

**Challenge and how I handled it.** The biggest challenge was adapting to the dataset changes, and the crawled dataset was messy. I handled it by building rule-based province extractions and giving each jobs 2 labels, Core or Data-related.

**Technical and teamwork learning.** I learned so many new things like data crawling and ways to compare regression models, especially heteroscedasticity (that word sounds so cool). For teamwork, I broke down my code into small sections, which improves readability.

**What I would improve next time.** I think we have to agree on a finalized dataset first before starting the analysis to avoid wasting time on a script just to rewrite it later. Communication could have been a lot better too. Team members barely gave any updates on their parts, thus leading to having to rewrite some scripts. Furthermore, I personally had difficulty finding the dataset because it was 4 subfolders deep in a folder and no one mentioned it.

</div>

## References

<div class="references">

Pham Dinh, H., Nguyen Huy, H., & El-Haj, M. (2026). VietJobs: A Vietnamese Job Advertisement Dataset. In Proceedings of the Fifteenth Language Resources and Evaluation Conference (pp. 6322–6331). ELRA Language Resource Association. <https://doi.org/10.63317/2nkvn5bc8dou>

VinNLP. (2026). VietJobs [Source repository and extraction code]. [github.com/VinNLP/VietJobs](https://github.com/VinNLP/VietJobs)

Pham Dinh, H. (n.d.). VietJobs [Dataset]. Hugging Face. [huggingface.co/datasets/dinhieufam/VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs)

DATA2010 Group 3. (2026). DATA2010 Final Project Group 3 [Project repository, commit bc460c6; run on the crawled dataset saved in commit 41ce3d3]. [github.com/longlinh123456/dsp_project](https://github.com/longlinh123456/dsp_project/tree/bc460c686c16ba1b288df60cac8430925c3c2e74)

DATA2010 Group 3. (2026). CareerMapVN [Crawl, analysis and dashboard repository, commit 702f7d4]. [github.com/Cuki2910/CareerMapVN](https://github.com/Cuki2910/CareerMapVN/tree/702f7d4c99267ff5f12f073ac159ec8872443e9c)

VinUniversity. (2026). DATA2010 Data Science Programming Project: Phase 2 final report and code, and individual reflection [Course guidelines].

</div>

<div class="pb"></div>

## Appendix — Repository files and submission details

<a id="sources"></a>

### Source files

**Table 7.** Files behind the numbered notes in the text. Paths are in github.com/Cuki2910/CareerMapVN at commit 702f7d4.

| Note | What it is | File |
|---:|---|---|
| 1 | Crawler | [crawling](https://github.com/Cuki2910/CareerMapVN/tree/702f7d4c99267ff5f12f073ac159ec8872443e9c/crawling) |
| 2 | Data dictionary and dataset provenance | [data/README.md](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/data/README.md) |
| 3 | Pipeline method, code and inputs | [docs/data_pipeline.md](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/docs/data_pipeline.md) |
| 4 | Pilot commands | [Makefile](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/Makefile) |
| 5 | Report build script | [report/build_report.py](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/report/build_report.py) |
| 6 | Validation instructions and annotation sheets | [data/analysis/validation](https://github.com/Cuki2910/CareerMapVN/tree/702f7d4c99267ff5f12f073ac159ec8872443e9c/data/analysis/validation) |
| 7 | Validation scoring | [analysis/05_validate.py](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/analysis/05_validate.py) |
| 8 | Location analysis (Section 3) | [scripts/01_job_distribution.ipynb](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/scripts/01_job_distribution.ipynb) |
| 9 | Category analysis (Section 4) | [scripts/03_skills_by_category.ipynb](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/scripts/03_skills_by_category.ipynb) |
| 10 | Salary models and evaluation (Section 5) | [scripts/04_salary.ipynb](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/scripts/04_salary.ipynb) |
| 11 | Streamlit dashboard | [dashboard/app.py](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/dashboard/app.py) |
| 12 | Dashboard test | [dashboard/test_app.py](https://github.com/Cuki2910/CareerMapVN/blob/702f7d4c99267ff5f12f073ac159ec8872443e9c/dashboard/test_app.py) |

### Reproduction commands

```
make setup, then make analysis, then make test
make dashboard
make validation-report
```

The dashboard uses the checked-in dataset and has province, tier, role and skill filters.

### Submission reproducibility

The numbers in this report come from commit 702f7d4 (25 December 2026). The crawl list and the model labels are saved in the repository, so the analysis runs without an API key.

- Report source and build command: report/report.md, built with make report
- Exported report: report/report.pdf
- Data metadata: data/README.md
- Dashboard: make dashboard runs it on your own computer; the online version is careermapvn.streamlit.app
- Reviewed analysis commit: 702f7d4

<div class="pb"></div>

## Bonus — Interactive dashboard

We turned our results into a public web app, [careermapvn.streamlit.app](https://careermapvn.streamlit.app), so that students and job seekers can explore and interact with the data conveniently. We built it with Streamlit and Plotly, and it runs on Streamlit Community Cloud.<sup>[11](#sources)</sup>

<figure><img src="dashboard_map.png" style="width:80%" alt="The Map page of the dashboard."><figcaption><strong>Figure 5.</strong> The Map page of the dashboard.</figcaption></figure>

### What users can do

- **Map:** colour the 34 provinces by share of data-related ads, number of ads, demand for one skill or median salary, and click a province to see its main skills and roles.
- **Roles & Industries, Skills and Salary:** compare roles, industries, job categories and regions. Filters for province, role, industry, experience and skills change these pages.
- **Salary Estimator:** choose a role, location, industry, experience and skill areas to get a typical salary and a likely range.
- **Career Match:** upload or paste a CV to see which roles fit it best, and get a learning plan for the missing skills.
- **Explore Postings:** search the ads behind the numbers and download them as a CSV file.

### How it works

The dashboard reads small data files that our pipeline exports, so it covers the same 2,582 ads in Vietnam as this report. The Salary Estimator is separate from Model 2: it predicts the logarithm of salary and also uses groups of skills. Career Match looks for the same 55 skills in a CV then scores how well they match what each role asks for.

### Testing and limits

An automated test opens every page, tries the filters and a sample CV, and checks the main numbers against our notebooks.<sup>[12](#sources)</sup> The dashboard has the same limits as our data, so salaries only come from ads that publish them. Career Match can miss skills that are worded in an unusual way, and it does not predict who will be hired. It also has an optional AI mode, which sends the CV to Google Gemini but only if the user turns it on. Emails, phone numbers and links are removed beforehand, but names are not. Therefore, privacy protection could be further improved in later development.
