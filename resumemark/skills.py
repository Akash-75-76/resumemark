"""A plain list of skills and the other names people use for them."""
import re

# name: other spellings. A leading "=" means the capital letters matter (Go, R, C).
_RAW = """
Python|JavaScript: js, ecmascript|TypeScript: ts|Java|C++: cpp|C#: c sharp, csharp|=C|=Go: golang|Rust|PHP|Ruby|Kotlin|Swift|Scala|=R|Dart|Perl|Bash: shell scripting, shell script|SQL
HTML: html5|CSS: css3|Sass: scss|Tailwind CSS: tailwind, tailwindcss|Bootstrap|React: reactjs, react.js|Next.js: nextjs, next js|Angular: angularjs|Vue: vuejs, vue.js|Svelte|Redux: redux toolkit|jQuery|Vite|Webpack
Node.js: nodejs, node js, node|Express: expressjs, express.js|NestJS: nest.js|FastAPI|Django|Flask|Spring Boot: springboot, spring framework|.NET: dotnet, asp.net, .net core|Laravel|Ruby on Rails: rails|GraphQL|REST APIs: rest api, restful, restful apis, rest|gRPC|WebSockets: websocket, socket.io|Microservices: microservice, micro services
PostgreSQL: postgres, psql|MySQL|MongoDB: mongo|SQLite|Redis|DynamoDB|Oracle Database: oracle db, pl/sql|SQL Server: mssql, ms sql|Cassandra|Elasticsearch: elastic search|Firebase: firestore|Supabase|Prisma|Snowflake|NoSQL
AWS: amazon web services|Azure: microsoft azure|Google Cloud: gcp, google cloud platform|EC2|S3|AWS Lambda: lambda|API Gateway|CloudFormation|Vercel|Serverless
Docker: containerization, containers|Kubernetes: k8s|Terraform|Ansible|Jenkins|GitHub Actions|GitLab CI|CI/CD: ci cd, continuous integration, continuous delivery, continuous deployment|Nginx|Linux: unix|Prometheus|Grafana|DevOps|Infrastructure as Code: iac
Git: version control|GitHub|GitLab|Bitbucket|Jira|Agile: scrum|Postman|Figma
Machine Learning: ml|Deep Learning|NLP: natural language processing|Computer Vision|PyTorch|TensorFlow|Keras|scikit-learn: sklearn|Pandas|NumPy|Hugging Face: huggingface|Transformers|BERT|Large Language Models: llm, llms|Generative AI: genai, gen ai|RAG: retrieval augmented generation, retrieval-augmented generation|LangChain|LlamaIndex|Vector Databases: vector database, pinecone, pgvector, chroma, faiss|Prompt Engineering|MediaPipe|OpenCV|spaCy|MLOps|ONNX|AI Agents: agentic, ai agent
Kafka: apache kafka|RabbitMQ|Celery|Spark: apache spark, pyspark|Hadoop|Airflow: apache airflow|ETL|Power BI: powerbi|Tableau|=Excel: ms excel, microsoft excel|Data Analysis: data analytics
Unit Testing: unit tests|Jest|Vitest|PyTest|JUnit|Selenium|Cypress|Playwright|Test Automation: automated testing
OAuth: oauth2, oauth 2.0|JWT: json web token|RBAC: role-based access control, role based access|Authentication|Cybersecurity: information security
Data Structures: dsa, algorithms|OOP: object oriented programming, object-oriented programming, object-oriented|System Design|Operating Systems|Computer Networks: networking|DBMS: database management|Design Patterns
Android|iOS|React Native|Flutter|Streamlit|WordPress|SAP|Salesforce|ServiceNow|Stripe|Webhooks: webhook|Clerk|Inngest
Communication: communication skills, communicator|Teamwork: team player, collaboration, collaborate, collaborative|Problem Solving: problem-solving|Leadership
"""
SOFT = {"Communication", "Teamwork", "Problem Solving", "Leadership"}


def _pattern(words: list[str], exact: bool) -> re.Pattern[str]:
    body = "|".join(sorted((re.escape(w).replace(r"\ ", r"[\s-]+") for w in words), key=len, reverse=True))
    return re.compile(rf"(?<![\w.+#-])(?:{body})(?![\w+#]|\.\w|-\w)", 0 if exact else re.I)


SKILLS: dict[str, list[re.Pattern[str]]] = {}
for _item in (x.strip() for line in _RAW.strip().splitlines() for x in line.split("|")):
    _name, _, _alts = _item.partition(":")
    _exact, _name = _name.startswith("="), _name.lstrip("=").strip()
    _others = [a.strip() for a in _alts.split(",") if a.strip()]
    SKILLS[_name] = [_pattern([_name], _exact)] + ([_pattern(_others, False)] if _others else [])


# Knowing the skill on the left also shows the ones on the right.
IMPLIES = {
    "Unit Testing": "Jest Vitest PyTest JUnit", "SQL": "PostgreSQL MySQL SQLite", "React": "Next.js Redux", "Node.js": "Express NestJS",
    "CI/CD": "GitHub Actions|Jenkins|GitLab CI", "Git": "GitHub GitLab Bitbucket", "AWS": "EC2|S3|AWS Lambda|DynamoDB", "OAuth": "Clerk",
    "Machine Learning": "PyTorch|TensorFlow|scikit-learn|NLP|Computer Vision|BERT|Deep Learning|Hugging Face", "NLP": "BERT|spaCy|Transformers",
    "Large Language Models": "RAG|LangChain|LlamaIndex|Prompt Engineering", "Generative AI": "Large Language Models|RAG|LangChain",
    "Computer Vision": "OpenCV|MediaPipe", "Authentication": "JWT|OAuth|Clerk",
}


def find(text: str) -> list[str]:
    """Skills named in the text."""
    plain = re.sub(r"github[\s-]+actions", "\x00", text, flags=re.I)  # so that "GitHub Actions" is not also "GitHub"
    return [name for name, ps in SKILLS.items() if any(p.search(plain if name == "GitHub" else text) for p in ps)]


def known(text: str) -> set[str]:
    """Skills named in the text, plus the ones they clearly include."""
    have = set(find(text))
    for _ in range(2):  # twice, so BERT gives NLP and NLP gives Machine Learning
        for broad, narrow in IMPLIES.items():
            if have & set(narrow.split("|") if "|" in narrow else narrow.split()):
                have.add(broad)
    return have
