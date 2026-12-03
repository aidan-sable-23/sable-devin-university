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
package org.apache.fineract.infrastructure.core.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.apache.fineract.infrastructure.core.domain.FineractPlatformTenant;
import org.apache.fineract.infrastructure.core.domain.FineractPlatformTenantConnection;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationContext;
import org.springframework.test.util.ReflectionTestUtils;

@ExtendWith(MockitoExtension.class)
class TenantRoutingDataSourceTest {

    @Mock
    private ApplicationContext applicationContext;

    @Mock
    private RoutingDataSourceService perTenantService;

    @Mock
    private RoutingDataSourceService tenantStoreService;

    @Mock
    private DataSource defaultTenantStoreDataSource;

    @Mock
    private DataSourcePerTenantServiceFactory dataSourcePerTenantServiceFactory;

    @BeforeEach
    void setUp() {
        ThreadLocalContextUtil.clearTenant();
        ThreadLocalContextUtil.clearDataSourceContext();
    }

    @AfterEach
    void tearDown() {
        ThreadLocalContextUtil.clearTenant();
        ThreadLocalContextUtil.clearDataSourceContext();
    }

    @Test
    void shouldSelectPerTenantServiceByDefaultAndTenantStoreServiceWhenTenantsContextIsSet() {
        RoutingDataSourceServiceFactory factory = new RoutingDataSourceServiceFactory();
        ReflectionTestUtils.setField(factory, "applicationContext", applicationContext);

        given(applicationContext.getBean("tomcatJdbcDataSourcePerTenantService", RoutingDataSourceService.class))
                .willReturn(perTenantService);
        given(applicationContext.getBean("dataSourceForTenants", RoutingDataSourceService.class)).willReturn(tenantStoreService);

        ThreadLocalContextUtil.clearDataSourceContext();
        assertThat(factory.determineDataSourceService()).isSameAs(perTenantService);

        ThreadLocalContextUtil.setDataSourceContext(ThreadLocalContextUtil.CONTEXT_TENANTS);
        assertThat(factory.determineDataSourceService()).isSameAs(tenantStoreService);
    }

    @Test
    void shouldDelegateRoutingDataSourceConnectionsToResolvedTargetDataSource() throws SQLException {
        RoutingDataSourceServiceFactory factory = mock(RoutingDataSourceServiceFactory.class);
        RoutingDataSourceService service = mock(RoutingDataSourceService.class);
        DataSource targetDataSource = mock(DataSource.class);
        Connection connection = mock(Connection.class);
        Connection authConnection = mock(Connection.class);

        given(factory.determineDataSourceService()).willReturn(service);
        given(service.retrieveDataSource()).willReturn(targetDataSource);
        given(targetDataSource.getConnection()).willReturn(connection);
        given(targetDataSource.getConnection("user", "pass")).willReturn(authConnection);

        RoutingDataSource routingDataSource = new RoutingDataSource();
        ReflectionTestUtils.setField(routingDataSource, "dataSourceServiceFactory", factory);

        assertThat(routingDataSource.determineTargetDataSource()).isSameAs(targetDataSource);
        assertThat(routingDataSource.getConnection()).isSameAs(connection);
        assertThat(routingDataSource.getConnection("user", "pass")).isSameAs(authConnection);
    }

    @Test
    void shouldRouteAndCacheDataSourcesPerTenantBasedOnThreadLocalContext() {
        TomcatJdbcDataSourcePerTenantService service = new TomcatJdbcDataSourcePerTenantService(defaultTenantStoreDataSource,
                dataSourcePerTenantServiceFactory);

        // No tenant in ThreadLocal -> falls back to default tenantDataSource
        assertThat(service.retrieveDataSource()).isSameAs(defaultTenantStoreDataSource);
        verifyNoInteractions(dataSourcePerTenantServiceFactory);

        FineractPlatformTenantConnection connectionA = mock(FineractPlatformTenantConnection.class);
        given(connectionA.getConnectionId()).willReturn(1L);
        FineractPlatformTenant tenantA = new FineractPlatformTenant(1L, "tenant-a", "Tenant A", "UTC", connectionA);
        DataSource dataSourceA = mock(DataSource.class);
        given(dataSourcePerTenantServiceFactory.createNewDataSourceFor(connectionA)).willReturn(dataSourceA);

        FineractPlatformTenantConnection connectionB = mock(FineractPlatformTenantConnection.class);
        given(connectionB.getConnectionId()).willReturn(2L);
        FineractPlatformTenant tenantB = new FineractPlatformTenant(2L, "tenant-b", "Tenant B", "UTC", connectionB);
        DataSource dataSourceB = mock(DataSource.class);
        given(dataSourcePerTenantServiceFactory.createNewDataSourceFor(connectionB)).willReturn(dataSourceB);

        ThreadLocalContextUtil.setTenant(tenantA);
        assertThat(service.retrieveDataSource()).isSameAs(dataSourceA);

        ThreadLocalContextUtil.setTenant(tenantB);
        assertThat(service.retrieveDataSource()).isSameAs(dataSourceB);

        // Switching back to tenant A reuses the cached datasource without recreating it
        ThreadLocalContextUtil.setTenant(tenantA);
        assertThat(service.retrieveDataSource()).isSameAs(dataSourceA);

        verify(dataSourcePerTenantServiceFactory, times(1)).createNewDataSourceFor(connectionA);
        verify(dataSourcePerTenantServiceFactory, times(1)).createNewDataSourceFor(connectionB);
    }
}
