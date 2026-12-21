pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        SERVICES = 'frontend product-service order-service'
    }

    stages {
        stage('Code Fetch') {
            steps {
                checkout scm
                sh '''
                    echo "Repository : $GIT_URL"
                    echo "Branch     : $GIT_BRANCH"
                    echo "Commit     : $GIT_COMMIT"
                    git log -1 --pretty=format:"Author: %an%nMessage: %s"
                    echo
                    echo "Checkout status: OK"
                '''
            }
        }

        stage('Build') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                    for s in $SERVICES; do
                        echo "=== Building $s ==="
                        pip install --quiet --user -r $s/requirements.txt
                        python -m py_compile $s/app.py
                        echo "$s build OK"
                    done
                '''
            }
        }

        stage('Unit Tests') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                    mkdir -p reports
                    pip install --quiet --user pytest
                    for s in $SERVICES; do
                        pip install --quiet --user -r $s/requirements.txt
                        echo "=== Testing $s ==="
                        (cd $s && python -m pytest -v --junitxml=../reports/$s.xml)
                    done
                '''
            }
            post {
                always {
                    junit 'reports/*.xml'
                }
            }
        }

        stage('Docker Build & Push') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                                                  usernameVariable: 'DH_USER',
                                                  passwordVariable: 'DH_PASS')]) {
                    sh '''
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                        for s in $SERVICES; do
                            IMAGE=$DH_USER/microshop-$s
                            docker build -t $IMAGE:$BUILD_NUMBER -t $IMAGE:latest \
                                --build-arg VERSION=build-$BUILD_NUMBER $s
                            docker push $IMAGE:$BUILD_NUMBER
                            docker push $IMAGE:latest
                        done
                        docker logout
                    '''
                }
            }
        }
    }

    post {
        success { echo 'Pipeline finished successfully.' }
        failure { echo 'Pipeline FAILED. Later stages were skipped.' }
    }
}
