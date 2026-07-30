"""
learning_resources.py

Maps skills from extractor.SKILLS_VOCAB to a free learning resource
(documentation, Coursera, or YouTube), used to turn "What To Change" gap
suggestions into clickable next steps. Anything not in the curated map
falls back to a generic YouTube search link. No external API calls.
"""

from urllib.parse import quote_plus

LEARNING_RESOURCES = {
    # Programming languages
    "python": {"label": "Python official tutorial", "url": "https://docs.python.org/3/tutorial/"},
    "java": {"label": "Oracle Java tutorials", "url": "https://docs.oracle.com/javase/tutorial/"},
    "javascript": {"label": "MDN JavaScript guide", "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"},
    "typescript": {"label": "TypeScript handbook", "url": "https://www.typescriptlang.org/docs/handbook/intro.html"},
    "c++": {"label": "learncpp.com", "url": "https://www.learncpp.com/"},
    "c#": {"label": "Microsoft Learn: C#", "url": "https://learn.microsoft.com/en-us/dotnet/csharp/"},
    "go": {"label": "A Tour of Go", "url": "https://go.dev/tour/"},
    "rust": {"label": "The Rust Book", "url": "https://doc.rust-lang.org/book/"},
    "ruby": {"label": "Ruby official documentation", "url": "https://www.ruby-lang.org/en/documentation/"},
    "php": {"label": "PHP Manual", "url": "https://www.php.net/manual/en/"},
    "swift": {"label": "Swift.org documentation", "url": "https://www.swift.org/documentation/"},
    "kotlin": {"label": "Kotlin docs", "url": "https://kotlinlang.org/docs/home.html"},
    "scala": {"label": "Scala documentation", "url": "https://docs.scala-lang.org/"},
    "r": {"label": "CRAN: An Introduction to R", "url": "https://cran.r-project.org/doc/manuals/r-release/R-intro.html"},
    "sql": {"label": "Coursera: SQL for Data Science", "url": "https://www.coursera.org/learn/sql-for-data-science"},
    "html": {"label": "MDN HTML basics", "url": "https://developer.mozilla.org/en-US/docs/Web/HTML"},
    "css": {"label": "MDN CSS basics", "url": "https://developer.mozilla.org/en-US/docs/Web/CSS"},

    # Frameworks / libraries
    "flask": {"label": "Flask official docs", "url": "https://flask.palletsprojects.com/"},
    "django": {"label": "Django official tutorial", "url": "https://docs.djangoproject.com/en/stable/intro/tutorial01/"},
    "fastapi": {"label": "FastAPI documentation", "url": "https://fastapi.tiangolo.com/"},
    "react": {"label": "React official docs", "url": "https://react.dev/learn"},
    "angular": {"label": "Angular documentation", "url": "https://angular.dev/overview"},
    "vue": {"label": "Vue.js guide", "url": "https://vuejs.org/guide/introduction.html"},
    "node.js": {"label": "Node.js documentation", "url": "https://nodejs.org/en/docs"},
    "express": {"label": "Express.js guide", "url": "https://expressjs.com/en/starter/installing.html"},
    "spring": {"label": "Spring Framework guides", "url": "https://spring.io/guides"},
    "tensorflow": {"label": "TensorFlow tutorials", "url": "https://www.tensorflow.org/tutorials"},
    "pytorch": {"label": "PyTorch tutorials", "url": "https://pytorch.org/tutorials/"},
    "keras": {"label": "Keras documentation", "url": "https://keras.io/getting_started/"},
    "scikit-learn": {"label": "scikit-learn tutorial", "url": "https://scikit-learn.org/stable/tutorial/index.html"},
    "pandas": {"label": "pandas documentation", "url": "https://pandas.pydata.org/docs/getting_started/index.html"},
    "numpy": {"label": "NumPy quickstart", "url": "https://numpy.org/doc/stable/user/quickstart.html"},
    "spacy": {"label": "spaCy 101", "url": "https://spacy.io/usage/spacy-101"},
    "nltk": {"label": "NLTK Book", "url": "https://www.nltk.org/book/"},

    # Data / ML
    "machine learning": {"label": "Coursera: Machine Learning Specialization", "url": "https://www.coursera.org/specializations/machine-learning-introduction"},
    "deep learning": {"label": "Coursera: Deep Learning Specialization", "url": "https://www.coursera.org/specializations/deep-learning"},
    "nlp": {"label": "Coursera: NLP Specialization", "url": "https://www.coursera.org/specializations/natural-language-processing"},
    "natural language processing": {"label": "Coursera: NLP Specialization", "url": "https://www.coursera.org/specializations/natural-language-processing"},
    "data analysis": {"label": "Coursera: Google Data Analytics", "url": "https://www.coursera.org/professional-certificates/google-data-analytics"},
    "data science": {"label": "Coursera: IBM Data Science", "url": "https://www.coursera.org/professional-certificates/ibm-data-science"},
    "data engineering": {"label": "Coursera: Data Engineering Foundations", "url": "https://www.coursera.org/learn/data-engineering-foundations"},
    "computer vision": {"label": "Coursera: Computer Vision Basics", "url": "https://www.coursera.org/learn/computer-vision-basics"},
    "artificial intelligence": {"label": "Coursera: AI For Everyone", "url": "https://www.coursera.org/learn/ai-for-everyone"},
    "statistics": {"label": "Khan Academy: Statistics & Probability", "url": "https://www.khanacademy.org/math/statistics-probability"},
    "etl": {"label": "ETL tutorial (YouTube)", "url": "https://www.youtube.com/results?search_query=etl+pipeline+tutorial"},

    # Cloud / DevOps
    "aws": {"label": "AWS Skill Builder", "url": "https://skillbuilder.aws/"},
    "azure": {"label": "Microsoft Learn: Azure", "url": "https://learn.microsoft.com/en-us/training/azure/"},
    "gcp": {"label": "Google Cloud Skills Boost", "url": "https://www.cloudskillsboost.google/"},
    "docker": {"label": "Docker: Get Started guide", "url": "https://docs.docker.com/get-started/"},
    "kubernetes": {"label": "Kubernetes official tutorials", "url": "https://kubernetes.io/docs/tutorials/"},
    "ci/cd": {"label": "GitHub Actions CI/CD docs", "url": "https://docs.github.com/en/actions/use-cases-and-examples/building-and-testing/about-continuous-integration"},
    "jenkins": {"label": "Jenkins user documentation", "url": "https://www.jenkins.io/doc/"},
    "terraform": {"label": "HashiCorp Terraform tutorials", "url": "https://developer.hashicorp.com/terraform/tutorials"},
    "linux": {"label": "Linux Journey", "url": "https://linuxjourney.com/"},
    "git": {"label": "Git official documentation", "url": "https://git-scm.com/doc"},
    "github": {"label": "GitHub Docs", "url": "https://docs.github.com/en/get-started"},
    "gitlab": {"label": "GitLab: Get started", "url": "https://about.gitlab.com/get-started/"},

    # Databases
    "mysql": {"label": "MySQL documentation", "url": "https://dev.mysql.com/doc/"},
    "postgresql": {"label": "PostgreSQL tutorial", "url": "https://www.postgresql.org/docs/current/tutorial.html"},
    "mongodb": {"label": "MongoDB University", "url": "https://learn.mongodb.com/"},
    "redis": {"label": "Redis documentation", "url": "https://redis.io/docs/latest/"},
    "elasticsearch": {"label": "Elastic getting started guide", "url": "https://www.elastic.co/guide/en/elasticsearch/reference/current/getting-started.html"},
    "sqlite": {"label": "SQLite documentation", "url": "https://www.sqlite.org/docs.html"},

    # Soft / general
    "project management": {"label": "Coursera: Google Project Management", "url": "https://www.coursera.org/professional-certificates/google-project-management"},
    "agile": {"label": "Atlassian Agile Coach", "url": "https://www.atlassian.com/agile"},
    "scrum": {"label": "Scrum.org: What is Scrum", "url": "https://www.scrum.org/resources/what-is-scrum"},
    "communication": {"label": "Coursera: Improving Communication Skills", "url": "https://www.coursera.org/learn/wharton-communication-skills"},
    "leadership": {"label": "Coursera: Leadership skills", "url": "https://www.coursera.org/browse/business/leadership-and-management"},
    "problem solving": {"label": "MindTools: Problem Solving", "url": "https://www.mindtools.com/aqz1sc9/what-is-problem-solving"},
    "teamwork": {"label": "MindTools: Team Building", "url": "https://www.mindtools.com/an0kmvd/team-building-exercises-communication"},
}


def get_resource(skill):
    """
    Return a {'label', 'url'} learning resource for `skill`. Anything not
    in the curated map gets a generic YouTube-search fallback so every
    missing skill always has somewhere to click.
    """
    if not skill:
        return None
    key = skill.strip().lower()
    if key in LEARNING_RESOURCES:
        return LEARNING_RESOURCES[key]

    query = quote_plus(f"{skill} tutorial for beginners")
    return {
        "label": f"Search YouTube for {skill} tutorials",
        "url": f"https://www.youtube.com/results?search_query={query}",
    }
