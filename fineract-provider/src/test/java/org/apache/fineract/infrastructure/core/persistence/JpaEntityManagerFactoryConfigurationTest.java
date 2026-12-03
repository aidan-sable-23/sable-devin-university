/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.lang.reflect.Method;
import java.util.Map;
import java.util.stream.Stream;
import org.apache.fineract.infrastructure.core.config.JPAConfig;
import org.apache.fineract.infrastructure.core.domain.AuditorAwareImpl;
import org.apache.fineract.infrastructure.core.service.RoutingDataSource;
import org.apache.fineract.infrastructure.core.service.database.DatabaseType;
import org.apache.fineract.infrastructure.core.service.database.DatabaseTypeResolver;
import org.eclipse.persistence.config.PersistenceUnitProperties;
import org.eclipse.persistence.config.TargetDatabase;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.autoconfigure.orm.jpa.EntityManagerFactoryBuilderCustomizer;
import org.springframework.boot.autoconfigure.orm.jpa.JpaProperties;
import org.springframework.boot.autoconfigure.transaction.TransactionManagerCustomizers;
import org.springframework.boot.orm.jpa.EntityManagerFactoryBuilder;
import org.springframework.context.annotation.DependsOn;
import org.springframework.context.annotation.Primary;
import org.springframework.orm.jpa.LocalContainerEntityManagerFactoryBean;
import org.springframework.orm.jpa.persistenceunit.MutablePersistenceUnitInfo;
import org.springframework.orm.jpa.persistenceunit.PersistenceUnitManager;
import org.springframework.orm.jpa.vendor.AbstractJpaVendorAdapter;
import org.springframework.orm.jpa.vendor.EclipseLinkJpaVendorAdapter;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.jta.JtaTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@ExtendWith(MockitoExtension.class)
class JpaEntityManagerFactoryConfigurationTest {

    @Mock
    private RoutingDataSource routingDataSource;

    @Mock
    private DatabaseTypeResolver databaseTypeResolver;

    @Mock
    private ObjectProvider<JtaTransactionManager> jtaTransactionManagerProvider;

    @Mock
    private ObjectProvider<PersistenceUnitManager> persistenceUnitManagerProvider;

    @Mock
    private ObjectProvider<EntityManagerFactoryBuilderCustomizer> customizerProvider;

    private JpaProperties jpaProperties;
    private JpaEntityManagerFactoryConfiguration configuration;

    @BeforeEach
    void setUp() {
        jpaProperties = new JpaProperties();
        configuration = new JpaEntityManagerFactoryConfiguration(routingDataSource, jpaProperties, jtaTransactionManagerProvider,
                databaseTypeResolver);
    }

    @Test
    void shouldUseEclipseLinkJpaVendorAdapter() {
        AbstractJpaVendorAdapter vendorAdapter = configuration.createJpaVendorAdapter();

        assertThat(vendorAdapter).isInstanceOf(EclipseLinkJpaVendorAdapter.class);
    }

    @Test
    void shouldPinEclipseLinkVendorProperties() {
        Map<String, Object> vendorProperties = configuration.getVendorProperties();

        assertThat(vendorProperties).containsExactlyInAnyOrderEntriesOf(
                Map.of(PersistenceUnitProperties.WEAVING, "static", PersistenceUnitProperties.PERSISTENCE_CONTEXT_CLOSE_ON_COMMIT, "true",
                        PersistenceUnitProperties.CACHE_SHARED_DEFAULT, "false"));
    }

    @Test
    void shouldConfigureResourceLocalEntityManagerFactoryWithEclipseLinkProperties() {
        given(customizerProvider.orderedStream()).willReturn(Stream.empty());

        EntityManagerFactoryBuilder builder = configuration.entityManagerFactoryBuilder(configuration.createJpaVendorAdapter(),
                persistenceUnitManagerProvider, customizerProvider);
        LocalContainerEntityManagerFactoryBean emfBean = configuration.entityManagerFactory(builder);

        assertThat(emfBean.getPersistenceUnitName()).isEqualTo("jpa-pu");
        assertThat(emfBean.getDataSource()).isSameAs(routingDataSource);
        assertThat(emfBean.getJpaVendorAdapter()).isInstanceOf(EclipseLinkJpaVendorAdapter.class);
        assertThat(emfBean.getJpaPropertyMap()).containsEntry(PersistenceUnitProperties.WEAVING, "static")
                .containsEntry(PersistenceUnitProperties.PERSISTENCE_CONTEXT_CLOSE_ON_COMMIT, "true")
                .containsEntry(PersistenceUnitProperties.CACHE_SHARED_DEFAULT, "false");
    }

    @Test
    void shouldRequireTenantDatabaseUpgradeServiceBeforeEntityManagerFactory() throws NoSuchMethodException {
        Method method = JpaEntityManagerFactoryConfiguration.class.getMethod("entityManagerFactory", EntityManagerFactoryBuilder.class);

        DependsOn dependsOn = method.getAnnotation(DependsOn.class);
        assertThat(dependsOn).isNotNull();
        assertThat(dependsOn.value()).containsExactly("tenantDatabaseUpgradeService");
        assertThat(method.getAnnotation(Primary.class)).isNotNull();
    }

    @Test
    void shouldCreateResourceLocalExtendedJpaTransactionManager() {
        TransactionManagerCustomizers customizers = mock(TransactionManagerCustomizers.class);
        ObjectProvider<TransactionManagerCustomizers> provider = new ObjectProvider<>() {

            @Override
            public TransactionManagerCustomizers getObject(Object... args) {
                return customizers;
            }

            @Override
            public TransactionManagerCustomizers getIfAvailable() {
                return customizers;
            }

            @Override
            public TransactionManagerCustomizers getIfUnique() {
                return customizers;
            }

            @Override
            public TransactionManagerCustomizers getObject() {
                return customizers;
            }
        };

        PlatformTransactionManager txManager = configuration.transactionManager(provider);

        assertThat(txManager).isInstanceOf(ExtendedJpaTransactionManager.class);
        verify(customizers).customize(txManager);
    }

    @Test
    void shouldSelectTargetDatabaseInPersistenceUnitPostProcessor() {
        DatabaseSelectingPersistenceUnitPostProcessor postProcessor = new DatabaseSelectingPersistenceUnitPostProcessor(
                databaseTypeResolver);

        given(databaseTypeResolver.databaseType()).willReturn(DatabaseType.MYSQL);
        MutablePersistenceUnitInfo mysqlPui = new MutablePersistenceUnitInfo();
        postProcessor.postProcessPersistenceUnitInfo(mysqlPui);
        assertThat(mysqlPui.getProperties().getProperty(PersistenceUnitProperties.TARGET_DATABASE)).isEqualTo(TargetDatabase.MySQL);

        given(databaseTypeResolver.databaseType()).willReturn(DatabaseType.POSTGRESQL);
        MutablePersistenceUnitInfo pgPui = new MutablePersistenceUnitInfo();
        postProcessor.postProcessPersistenceUnitInfo(pgPui);
        assertThat(pgPui.getProperties().getProperty(PersistenceUnitProperties.TARGET_DATABASE)).isEqualTo(TargetDatabase.PostgreSQL);
    }

    @Test
    void shouldWireAuditorAwareAndTransactionTemplateInJpaConfig() {
        JPAConfig jpaConfig = new JPAConfig();
        PlatformTransactionManager txManager = new ExtendedJpaTransactionManager();

        assertThat(jpaConfig.auditorAware()).isInstanceOf(AuditorAwareImpl.class);
        TransactionTemplate txTemplate = jpaConfig.txTemplate(txManager);
        assertThat(txTemplate.getTransactionManager()).isSameAs(txManager);
    }
}
