# **CYB3023 Final**

## Starting Instructions
-  To start the application for the first time, run `docker compose up --build -d` in the CYB3023_Final-main parent directory containing the `docker-compose.yml` file
-  For subsequent startups of the application, run `docker compose up -d` in the CYB3023_Final-main parent directory
-  To ensure that the docker containers are running, run `docker compose ps`. If everything worked, you should see 4 containers
    - **fanfest_api** , **fanfest_postgres** , **fanfest_processor** , **redis_fanfest**
 
## Concurrency and Duplication Testing
-  To test concurrency and duplicate record entry, navigate to the CYB3023_Final-main parent directory and run `python3 test_concurrency.py`

## Reservation Insertion and Cancellation Web Page
-  To insert a reservation or test making a cancellation, FastAPI provides a webpage to perform these actions
-  Make sure the docker containers are up and running using `docker compose ps`
-  When they are all properly started and up, navigate to `http://localhost:8000/static/index.html` in your web browser
