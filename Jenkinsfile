pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: true,
                     description: 'Remove containers, images and Kubernetes resources at the end')
        string(name: 'CLEANUP_DELAY_MIN', defaultValue: '10',
               description: 'Minutes to wait before cleanup so the deployment and monitoring can be verified')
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
                    rm -rf reports && mkdir -p reports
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

        stage('Functional Tests (Selenium)') {
            environment {
                DH = 'tehreem4488'
                TEST_NET = "microshop-test-${env.BUILD_NUMBER}"
            }
            steps {
                sh '''
                    N=$TEST_NET
                    L="--label microshop-test=$BUILD_NUMBER"
                    docker network create $N

                    docker run -d $L --name pg-$BUILD_NUMBER --network $N --network-alias postgres \
                        -e POSTGRES_DB=microshop -e POSTGRES_USER=microshop -e POSTGRES_PASSWORD=microshop \
                        postgres:16-alpine

                    docker run -d $L --name product-$BUILD_NUMBER --network $N --network-alias product-service \
                        -e DB_HOST=postgres $DH/microshop-product-service:$BUILD_NUMBER

                    docker run -d $L --name order-$BUILD_NUMBER --network $N --network-alias order-service \
                        -e DB_HOST=postgres -e PRODUCT_SERVICE_URL=http://product-service:5001 \
                        $DH/microshop-order-service:$BUILD_NUMBER

                    docker run -d $L --name frontend-$BUILD_NUMBER --network $N --network-alias frontend \
                        -e PRODUCT_SERVICE_URL=http://product-service:5001 \
                        -e ORDER_SERVICE_URL=http://order-service:5002 \
                        $DH/microshop-frontend:$BUILD_NUMBER

                    docker run -d $L --name selenium-$BUILD_NUMBER --network $N --network-alias selenium \
                        --shm-size=1g selenium/standalone-chrome:latest

                    mkdir -p reports/screenshots
                    docker run --rm $L --network $N -u "$(id -u):$(id -g)" \
                        -v "$WORKSPACE":/ws -w /ws/tests/functional \
                        -e HOME=/tmp -e BASE_URL=http://frontend:5000 \
                        -e SELENIUM_URL=http://selenium:4444/wd/hub \
                        -e SCREENSHOT_DIR=/ws/reports/screenshots \
                        python:3.12-slim sh -c "pip install --quiet --user -r requirements.txt && python wait_ready.py && python -m pytest -v --junitxml=/ws/reports/selenium.xml"
                '''
            }
            post {
                always {
                    sh '''
                        for n in frontend product order; do
                            echo "--- last logs of $n-$BUILD_NUMBER ---"
                            docker logs --tail 10 $n-$BUILD_NUMBER 2>&1 || true
                        done
                        docker ps -aq --filter label=microshop-test=$BUILD_NUMBER | xargs -r docker rm -f
                        docker network rm $TEST_NET || true
                    '''
                    junit testResults: 'reports/selenium.xml', allowEmptyResults: true
                    archiveArtifacts artifacts: 'reports/screenshots/**', allowEmptyArchive: true
                }
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                sh '''
                    kubectl apply -f k8s/postgres.yaml -f k8s/hpa.yaml
                    sed "s#:latest#:$BUILD_NUMBER#" k8s/apps.yaml | kubectl apply -f -
                    for s in $SERVICES; do
                        kubectl rollout status deployment/$s -n microshop --timeout=240s
                    done
                    kubectl get pods,svc,hpa -n microshop
                '''
            }
        }

        stage('Cleanup') {
            when { expression { params.RUN_CLEANUP } }
            steps {
                echo "Waiting ${params.CLEANUP_DELAY_MIN} minute(s) before cleanup so the deployment and monitoring can be verified..."
                sleep time: params.CLEANUP_DELAY_MIN.toInteger(), unit: 'MINUTES'
                sh '''
                    echo "--- Kubernetes cleanup ---"
                    kubectl delete -f k8s/hpa.yaml --ignore-not-found
                    kubectl delete -f k8s/apps.yaml --ignore-not-found
                    kubectl delete -f k8s/postgres.yaml --ignore-not-found
                    kubectl delete -f monitoring/grafana.yaml -f monitoring/prometheus.yaml --ignore-not-found
                    kubectl delete deployment,service,serviceaccount -n kube-system -l app.kubernetes.io/name=kube-state-metrics --ignore-not-found
                    kubectl delete clusterrole,clusterrolebinding -l app.kubernetes.io/name=kube-state-metrics --ignore-not-found
                    echo "--- Docker cleanup ---"
                    docker ps -aq --filter label=microshop-test | xargs -r docker rm -f
                    docker ps -a --format '{{.ID}} {{.Image}}' | grep -i microshop | awk '{print $1}' | xargs -r docker rm -f
                    docker images --format '{{.Repository}}:{{.Tag}}' | grep -i microshop | xargs -r docker rmi -f
                    echo "--- Remaining Kubernetes resources ---"
                    kubectl get all -A | grep -E "microshop|monitoring" || echo "No microshop/monitoring resources left"
                '''
            }
        }
    }

    post {
        success { echo 'Pipeline finished successfully.' }
        failure { echo 'Pipeline FAILED. Later stages were skipped.' }
    }
}
