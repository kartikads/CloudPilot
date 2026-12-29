
pipeline {
    agent any

    options {
        timestamps()
        timeout(time: 15, unit: 'MINUTES')
    }

    parameters {
        string(
            name: 'GIT_URL',
            defaultValue: '',
            description: 'GitHub repository URL to deploy'
        )

        choice(
            name: 'DEPLOY_TARGET',
            choices: ['PRIVATE'],
            description: 'Deployment environment'
        )
    }

    stages {
        stage('Validate Repository') {
            steps {
                script {
                    if (!params.GIT_URL.startsWith('https://github.com/')) {
                        error('Please provide a valid GitHub repository URL.')
                    }
                }
                echo 'GitHub repository URL validated.'
            }
        }

        stage('Checkout GitHub Project') {
            steps {
                dir('submitted-project') {
                    git(
                        branch: 'main',
                        url: params.GIT_URL
                    )

                    script {
                        if (!fileExists('Dockerfile')) {
                            error('Dockerfile not found in the submitted repository.')
                        }
                    }

                    echo 'GitHub project checked out successfully.'
                }
            }
        }

        stage('Deploy to Private Cloud') {
            steps {
                script {
                    sshagent(credentials: ['cloudpilot-ubuntu']) {
                        powershell '''
                            $remoteCommand = "rm -rf ~/CloudPilot-deploy && git clone --depth 1 '$env:GIT_URL' ~/CloudPilot-deploy && cd ~/CloudPilot-deploy && sudo docker build -t cloudpilot:jenkins . && sudo docker save cloudpilot:jenkins -o /tmp/cloudpilot.tar && sudo k3s ctr images import /tmp/cloudpilot.tar && sudo kubectl set image deployment/cloudpilot cloudpilot=cloudpilot:jenkins && sudo kubectl rollout status deployment/cloudpilot --timeout=120s"

                            ssh -p 2222 -o StrictHostKeyChecking=no cloudpilot@127.0.0.1 $remoteCommand

                            if ($LASTEXITCODE -ne 0) {
                                throw "Private cloud deployment failed."
                            }
                        '''
                    }
                }
            }
        }
    }

    post {
        success {
            echo 'CloudPilot: Private cloud deployment completed successfully.'
        }

        failure {
            echo 'CloudPilot: Deployment failed. Check the stage logs.'
        }
    }
}
