# Cursor Support Router

A Streamlit demo inspired by intelligent case-routing systems for support engineering managers. The app simulates routing incoming Cursor support tickets to engineers based on ticket category, priority, sentiment, current workload, and specialist skills.

## Features

- **Live Queue Dashboard**: 20 realistic Cursor support tickets with priority and sentiment color coding.
- **Skill-Based Routing**: A `Route Ticket` action assigns waiting tickets to capacity-available engineers with matching skills.
- **Engineer Workload**: Six support engineers, active ticket counts, capacity, load percentages, progress bars, and a fairness score based on the Gini coefficient.
- **Manager Controls**: Emergency Stop, Urgent Only, and All Hands override modes with a live routing status indicator.
- **Escalation Log**: Last 10 escalations with timestamp, ticket ID, and reason.

## Project Structure

```text
app.py
data/
  engineers.py
  tickets.py
utils/
  router.py
requirements.txt
README.md
```

## Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app uses Streamlit, pandas, and Plotly with a dark professional theme.
