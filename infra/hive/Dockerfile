FROM apache/hive:4.0.1
# The image ships no Postgres JDBC driver; the metastore needs it to keep table definitions in Postgres.
ADD --chmod=644 https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.4/postgresql-42.7.4.jar /opt/hive/lib/postgres.jar

# Tez's default of 120 counters per job is too low for multi-join marts ("Counters limit exceeded").
# It must be in hive-site.xml: Tez reads its limits once per JVM, so a session SET comes too late.
USER root
RUN sed -i 's#</configuration>#<property><name>tez.counters.max</name><value>2000</value></property><property><name>tez.counters.max.groups</name><value>500</value></property></configuration>#' /opt/hive/conf/hive-site.xml \
 && grep -q 'tez.counters.max' /opt/hive/conf/hive-site.xml
USER hive
