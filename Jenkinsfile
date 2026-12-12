// Declarative pipeline: the same suite on Jenkins, with parallel stages and published reports.
pipeline {
  agent { docker { image 'python:3.12-slim' } }
  options { timeout(time: 20, unit: 'MINUTES'); timestamps() }
  triggers { cron('H 5 * * *') }
  environment {
    EREVA_API_URL           = 'https://ereva-api-staging.onrender.com/api/v1'
    EREVA_SUPABASE_URL      = credentials('ereva-supabase-url')
    EREVA_SUPABASE_ANON_KEY = credentials('ereva-supabase-anon-key')
    EREVA_CUSTOMER          = credentials('ereva-customer')   // username/password credential
    EREVA_ORGANIZER         = credentials('ereva-organizer')
    EREVA_CUSTOMER_EMAIL     = "${EREVA_CUSTOMER_USR}"
    EREVA_CUSTOMER_PASSWORD  = "${EREVA_CUSTOMER_PSW}"
    EREVA_ORGANIZER_EMAIL    = "${EREVA_ORGANIZER_USR}"
    EREVA_ORGANIZER_PASSWORD = "${EREVA_ORGANIZER_PSW}"
  }
  stages {
    stage('Install') {
      steps {
        sh 'pip install -r requirements.txt'
        sh 'apt-get update -qq && apt-get install -y -qq nodejs npm curl >/dev/null && npm install -g newman newman-reporter-htmlextra'
      }
    }
    stage('Wake staging') {
      steps { sh 'curl -sf --retry 6 --retry-delay 10 --retry-all-errors "$EREVA_API_URL/health"' }
    }
    stage('Test') {
      parallel {
        stage('Smoke + security') {
          steps { sh 'pytest -m "smoke or security" --junitxml=reports/smoke.xml' }
        }
        stage('Postman (Newman)') {
          steps {
            sh '''newman run postman/ereva-api.postman_collection.json -e postman/ereva-staging.postman_environment.json \
              --env-var "supabaseUrl=$EREVA_SUPABASE_URL" --env-var "supabaseAnonKey=$EREVA_SUPABASE_ANON_KEY" \
              --env-var "customerEmail=$EREVA_CUSTOMER_EMAIL" --env-var "customerPassword=$EREVA_CUSTOMER_PASSWORD" \
              --env-var "organizerEmail=$EREVA_ORGANIZER_EMAIL" --env-var "organizerPassword=$EREVA_ORGANIZER_PASSWORD" \
              -r cli,junit,htmlextra --reporter-junit-export reports/newman.xml --reporter-htmlextra-export reports/newman.html'''
          }
        }
      }
    }
    stage('Full regression') {
      when { anyOf { branch 'main'; triggeredBy 'TimerTrigger' } }
      steps { sh 'pytest -m regression --junitxml=reports/regression.xml --alluredir=allure-results' }
    }
  }
  post {
    always {
      sh 'python scripts/cleanup_test_data.py || true'
      junit 'reports/*.xml'
      publishHTML(target: [reportDir: 'reports', reportFiles: 'newman.html', reportName: 'Newman report', keepAll: true])
      allure includeProperties: false, results: [[path: 'allure-results']]
    }
    failure { echo 'Notify the QA channel here (Slack/email plugin).' }
  }
}
