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
package org.apache.fineract.infrastructure.core.service.migration;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import javax.sql.DataSource;
import liquibase.exception.LiquibaseException;
import org.apache.fineract.infrastructure.core.config.FineractProperties;
import org.apache.fineract.infrastructure.core.domain.FineractPlatformTenant;
import org.apache.fineract.infrastructure.security.service.TenantDetailsService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TenantDatabaseUpgradeServiceTest {

    @Mock
    private TenantDetailsService tenantDetailsService;

    @Mock
    private DataSource tenantStoreDataSource;

    @Mock
    private TenantDatabaseStateVerifier databaseStateVerifier;

    @Mock
    private ExtendedSpringLiquibaseFactory liquibaseFactory;

    @Mock
    private TenantDataSourceFactory tenantDataSourceFactory;

    private FineractProperties fineractProperties;
    private TenantDatabaseUpgradeService upgradeService;

    @BeforeEach
    void setUp() {
        fineractProperties = new FineractProperties();
        FineractProperties.FineractModeProperties mode = new FineractProperties.FineractModeProperties();
        mode.setWriteEnabled(true);
        fineractProperties.setMode(mode);
        FineractProperties.FineractTenantProperties tenantProps = new FineractProperties.FineractTenantProperties();
        tenantProps.setHost("localhost");
        tenantProps.setPort(3306);
        fineractProperties.setTenant(tenantProps);

        upgradeService = new TenantDatabaseUpgradeService(tenantDetailsService, tenantStoreDataSource, fineractProperties,
                databaseStateVerifier, liquibaseFactory, tenantDataSourceFactory);
    }

    @Test
    void shouldMigrateTenantStoreBeforeTenantDatabasesOnInitialMigration() throws Exception {
        FineractPlatformTenant tenant1 = new FineractPlatformTenant(1L, "default", "Default", "UTC", null);
        FineractPlatformTenant tenant2 = new FineractPlatformTenant(2L, "secondary", "Secondary", "UTC", null);
        DataSource tenant1DataSource = mock(DataSource.class);
        DataSource tenant2DataSource = mock(DataSource.class);

        ExtendedSpringLiquibase initialTenantStoreLiquibase = mock(ExtendedSpringLiquibase.class);
        ExtendedSpringLiquibase tenantStoreLiquibase = mock(ExtendedSpringLiquibase.class);
        ExtendedSpringLiquibase initialTenant1Liquibase = mock(ExtendedSpringLiquibase.class);
        ExtendedSpringLiquibase tenant1Liquibase = mock(ExtendedSpringLiquibase.class);
        ExtendedSpringLiquibase initialTenant2Liquibase = mock(ExtendedSpringLiquibase.class);
        ExtendedSpringLiquibase tenant2Liquibase = mock(ExtendedSpringLiquibase.class);

        given(databaseStateVerifier.isLiquibaseDisabled()).willReturn(false);
        given(databaseStateVerifier.isFirstLiquibaseMigration(tenantStoreDataSource)).willReturn(true);
        given(databaseStateVerifier.isFlywayPresent(tenantStoreDataSource)).willReturn(false);
        given(liquibaseFactory.create(tenantStoreDataSource, "tenant_store_db", "initial_switch")).willReturn(initialTenantStoreLiquibase);
        given(liquibaseFactory.create(tenantStoreDataSource, "tenant_store_db")).willReturn(tenantStoreLiquibase);

        given(tenantDetailsService.findAllTenants()).willReturn(List.of(tenant1, tenant2));
        given(tenantDataSourceFactory.create(tenant1)).willReturn(tenant1DataSource);
        given(tenantDataSourceFactory.create(tenant2)).willReturn(tenant2DataSource);

        given(databaseStateVerifier.isFirstLiquibaseMigration(tenant1DataSource)).willReturn(true);
        given(databaseStateVerifier.isFlywayPresent(tenant1DataSource)).willReturn(false);
        given(liquibaseFactory.create(tenant1DataSource, "tenant_db", "initial_switch")).willReturn(initialTenant1Liquibase);
        given(liquibaseFactory.create(tenant1DataSource, "tenant_db")).willReturn(tenant1Liquibase);

        given(databaseStateVerifier.isFirstLiquibaseMigration(tenant2DataSource)).willReturn(true);
        given(databaseStateVerifier.isFlywayPresent(tenant2DataSource)).willReturn(false);
        given(liquibaseFactory.create(tenant2DataSource, "tenant_db", "initial_switch")).willReturn(initialTenant2Liquibase);
        given(liquibaseFactory.create(tenant2DataSource, "tenant_db")).willReturn(tenant2Liquibase);

        upgradeService.afterPropertiesSet();

        InOrder order = inOrder(initialTenantStoreLiquibase, tenantStoreLiquibase, tenantDetailsService, tenantDataSourceFactory,
                initialTenant1Liquibase, tenant1Liquibase, initialTenant2Liquibase, tenant2Liquibase);
        order.verify(initialTenantStoreLiquibase).afterPropertiesSet();
        order.verify(tenantStoreLiquibase).afterPropertiesSet();
        order.verify(tenantDetailsService).findAllTenants();
        order.verify(tenantDataSourceFactory).create(tenant1);
        order.verify(initialTenant1Liquibase).afterPropertiesSet();
        order.verify(tenant1Liquibase).afterPropertiesSet();
        order.verify(tenantDataSourceFactory).create(tenant2);
        order.verify(initialTenant2Liquibase).afterPropertiesSet();
        order.verify(tenant2Liquibase).afterPropertiesSet();
    }

    @Test
    void shouldMigrateTenantStoreBeforeTenantDatabasesOnSubsequentMigration() throws Exception {
        FineractPlatformTenant defaultTenant = new FineractPlatformTenant(1L, "default", "Default", "UTC", null);
        DataSource defaultTenantDataSource = mock(DataSource.class);
        ExtendedSpringLiquibase tenantStoreLiquibase = mock(ExtendedSpringLiquibase.class);
        ExtendedSpringLiquibase tenantLiquibase = mock(ExtendedSpringLiquibase.class);

        given(databaseStateVerifier.isLiquibaseDisabled()).willReturn(false);
        given(databaseStateVerifier.isFirstLiquibaseMigration(tenantStoreDataSource)).willReturn(false);
        given(liquibaseFactory.create(tenantStoreDataSource, "tenant_store_db")).willReturn(tenantStoreLiquibase);

        given(tenantDetailsService.findAllTenants()).willReturn(List.of(defaultTenant));
        given(tenantDataSourceFactory.create(defaultTenant)).willReturn(defaultTenantDataSource);
        given(databaseStateVerifier.isFirstLiquibaseMigration(defaultTenantDataSource)).willReturn(false);
        given(liquibaseFactory.create(defaultTenantDataSource, "tenant_db")).willReturn(tenantLiquibase);

        upgradeService.afterPropertiesSet();

        InOrder order = inOrder(tenantStoreLiquibase, tenantDetailsService, tenantDataSourceFactory, tenantLiquibase);
        order.verify(tenantStoreLiquibase).afterPropertiesSet();
        order.verify(tenantDetailsService).findAllTenants();
        order.verify(tenantDataSourceFactory).create(defaultTenant);
        order.verify(tenantLiquibase).afterPropertiesSet();
    }

    @Test
    void shouldNotMigrateTenantDatabasesWhenTenantStoreMigrationFails() throws Exception {
        ExtendedSpringLiquibase tenantStoreLiquibase = mock(ExtendedSpringLiquibase.class);
        given(databaseStateVerifier.isLiquibaseDisabled()).willReturn(false);
        given(databaseStateVerifier.isFirstLiquibaseMigration(tenantStoreDataSource)).willReturn(false);
        given(liquibaseFactory.create(tenantStoreDataSource, "tenant_store_db")).willReturn(tenantStoreLiquibase);
        doThrow(new LiquibaseException("tenant store failure")).when(tenantStoreLiquibase).afterPropertiesSet();

        assertThatThrownBy(() -> upgradeService.afterPropertiesSet()).isInstanceOf(RuntimeException.class)
                .hasMessageContaining("Error while migrating the schema").hasCauseInstanceOf(LiquibaseException.class);

        verifyNoInteractions(tenantDetailsService, tenantDataSourceFactory);
    }

    @Test
    void shouldSkipAllMigrationsWhenLiquibaseIsDisabledOrNotWriteInstance() throws Exception {
        given(databaseStateVerifier.isLiquibaseDisabled()).willReturn(true);

        upgradeService.afterPropertiesSet();

        verifyNoInteractions(tenantDetailsService, liquibaseFactory, tenantDataSourceFactory);
    }
}
