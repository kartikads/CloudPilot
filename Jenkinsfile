
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                echo 'CloudPilot source code checked out from GitHub.'
            }
        }

        stage('Verify Project') {
            steps {
                echo 'Checking CloudPilot project files...'
                bat 'dir'
            }
        }

        stage('Pipeline Complete') {
            steps {
                echo 'CloudPilot Jenkins pipeline executed successfully!'
            }
        }
    }
}
