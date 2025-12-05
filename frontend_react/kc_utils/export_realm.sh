CONTAINER=keycloak_keycloak_1

# docker exec $CONTAINER /opt/keycloak/bin/kc.sh export \
#   --dir /tmp \
#   --realm tvs_vote_app \
#   --users realm_file

docker cp $CONTAINER:/tmp/tvs_vote_app-realm.json ./tvs_vote_app-realm.json