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
package org.apache.fineract.infrastructure.core.config;

import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import jakarta.servlet.Filter;
import jakarta.servlet.ServletException;
import java.io.IOException;
import java.util.HashMap;
import java.util.List;
import org.apache.fineract.infrastructure.businessdate.service.BusinessDateReadPlatformService;
import org.apache.fineract.infrastructure.cache.service.CacheWritePlatformService;
import org.apache.fineract.infrastructure.configuration.domain.ConfigurationDomainService;
import org.apache.fineract.infrastructure.core.domain.FineractPlatformTenant;
import org.apache.fineract.infrastructure.core.serialization.ToApiJsonSerializer;
import org.apache.fineract.infrastructure.instancemode.filter.FineractInstanceModeApiFilter;
import org.apache.fineract.infrastructure.security.data.PlatformRequestLog;
import org.apache.fineract.infrastructure.security.exception.InvalidTenantIdentifierException;
import org.apache.fineract.infrastructure.security.filter.InsecureTwoFactorAuthenticationFilter;
import org.apache.fineract.infrastructure.security.filter.TenantAwareTenantIdentifierFilter;
import org.apache.fineract.infrastructure.security.filter.TwoFactorAuthenticationFilter;
import org.apache.fineract.infrastructure.security.service.BasicAuthTenantDetailsService;
import org.apache.fineract.infrastructure.security.service.TenantAwareJpaPlatformUserDetailsService;
import org.apache.fineract.infrastructure.security.service.TwoFactorService;
import org.apache.fineract.notification.service.NotificationReadPlatformService;
import org.apache.fineract.useradministration.domain.AppUser;
import org.springframework.boot.autoconfigure.web.ServerProperties;
import org.springframework.boot.test.util.TestPropertyValues;
import org.springframework.boot.web.server.Ssl;
import org.springframework.context.annotation.Bean;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockServletContext;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;

/**
 * Builds the real security filter chain of {@link SecurityConfig} or {@link OAuth2SecurityConfig} (whichever the given
 * properties enable) around mocked services, and sends mock requests through it.
 */
final class SecurityConfigTestSupport {

    static final String TENANT_HEADER = "Fineract-Platform-TenantId";
    static final String STAFF_USER = "mifos";
    static final String SELF_SERVICE_USER = "selfie";
    static final String PASSWORD = "password";
    static final String VALID_TOKEN_PREFIX = "token-of-";

    private SecurityConfigTestSupport() {}

    static AnnotationConfigWebApplicationContext start(Class<?> twoFactorConfiguration, String... properties) {
        AnnotationConfigWebApplicationContext context = new AnnotationConfigWebApplicationContext();
        context.setServletContext(new MockServletContext());
        TestPropertyValues.of(properties).applyTo(context);
        context.register(Collaborators.class, twoFactorConfiguration, SecurityConfig.class, OAuth2SecurityConfig.class);
        context.refresh();
        return context;
    }

    static MockHttpServletRequest request(String method, String pathInfo) {
        MockHttpServletRequest request = new MockHttpServletRequest(method, "/api/v1" + pathInfo);
        request.setServletPath("/api/v1");
        request.setPathInfo(pathInfo);
        request.setScheme("https");
        request.setSecure(true);
        request.setServerPort(8443);
        request.addHeader(TENANT_HEADER, "default");
        return request;
    }

    static Exchange send(AnnotationConfigWebApplicationContext context, MockHttpServletRequest request)
            throws ServletException, IOException {
        Filter springSecurityFilterChain = context.getBean("springSecurityFilterChain", Filter.class);
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain();
        springSecurityFilterChain.doFilter(request, response, chain);
        return new Exchange(response, chain.getRequest() != null);
    }

    static List<Class<?>> filterTypes(AnnotationConfigWebApplicationContext context) {
        return context.getBean(SecurityFilterChain.class).getFilters().stream().<Class<?>>map(Object::getClass).toList();
    }

    /**
     * @param reachedResource
     *            whether the security filter chain let the request through to the API
     */
    record Exchange(MockHttpServletResponse response, boolean reachedResource) {

        int status() {
            return response.getStatus();
        }
    }

    private static AppUser user(String username, boolean selfService) {
        AppUser user = mock(AppUser.class);
        when(user.getUsername()).thenReturn(username);
        when(user.getPassword()).thenReturn("{noop}" + PASSWORD);
        when(user.isEnabled()).thenReturn(true);
        when(user.isAccountNonExpired()).thenReturn(true);
        when(user.isAccountNonLocked()).thenReturn(true);
        when(user.isCredentialsNonExpired()).thenReturn(true);
        when(user.getAuthorities()).thenReturn(List.<GrantedAuthority>of());
        when(user.isSelfServiceUser()).thenReturn(selfService);
        return user;
    }

    // not @Configuration: these must stay out of the component scan of the Cucumber test context
    static class NoTwoFactor {

        @Bean
        TwoFactorAuthenticationFilter twoFactorAuthenticationFilter() {
            return new InsecureTwoFactorAuthenticationFilter();
        }
    }

    static class EnforcedTwoFactor {

        @Bean
        TwoFactorService twoFactorService() {
            return mock(TwoFactorService.class);
        }

        @Bean
        TwoFactorAuthenticationFilter twoFactorAuthenticationFilter(TwoFactorService twoFactorService) {
            return new TwoFactorAuthenticationFilter(twoFactorService);
        }
    }

    @EnableWebSecurity
    static class Collaborators {

        @Bean
        TenantAwareJpaPlatformUserDetailsService userDetailsService() {
            TenantAwareJpaPlatformUserDetailsService service = mock(TenantAwareJpaPlatformUserDetailsService.class);
            AppUser staff = user(STAFF_USER, false);
            AppUser selfService = user(SELF_SERVICE_USER, true);
            when(service.loadUserByUsername(anyString())).thenThrow(new UsernameNotFoundException("unknown user"));
            doReturn(staff).when(service).loadUserByUsername(STAFF_USER);
            doReturn(selfService).when(service).loadUserByUsername(SELF_SERVICE_USER);
            return service;
        }

        @Bean
        BasicAuthTenantDetailsService basicAuthTenantDetailsService() {
            BasicAuthTenantDetailsService service = mock(BasicAuthTenantDetailsService.class);
            FineractPlatformTenant tenant = mock(FineractPlatformTenant.class);
            when(service.loadTenantById(eq("default"), anyBoolean())).thenReturn(tenant);
            when(service.loadTenantById(eq("unknown"), anyBoolean())).thenThrow(new InvalidTenantIdentifierException("unknown tenant"));
            return service;
        }

        @Bean
        BusinessDateReadPlatformService businessDateReadPlatformService() {
            BusinessDateReadPlatformService service = mock(BusinessDateReadPlatformService.class);
            when(service.getBusinessDates()).thenReturn(new HashMap<>());
            return service;
        }

        @Bean
        @SuppressWarnings("unchecked")
        ToApiJsonSerializer<PlatformRequestLog> toApiJsonSerializer() {
            return mock(ToApiJsonSerializer.class);
        }

        @Bean
        ConfigurationDomainService configurationDomainService() {
            return mock(ConfigurationDomainService.class);
        }

        @Bean
        CacheWritePlatformService cacheWritePlatformService() {
            return mock(CacheWritePlatformService.class);
        }

        @Bean
        NotificationReadPlatformService notificationReadPlatformService() {
            return mock(NotificationReadPlatformService.class);
        }

        @Bean
        FineractProperties fineractProperties() {
            FineractProperties.FineractModeProperties mode = new FineractProperties.FineractModeProperties();
            mode.setReadEnabled(true);
            mode.setWriteEnabled(true);
            FineractProperties properties = new FineractProperties();
            properties.setMode(mode);
            return properties;
        }

        @Bean
        FineractInstanceModeApiFilter fineractInstanceModeApiFilter(FineractProperties fineractProperties) {
            return new FineractInstanceModeApiFilter(fineractProperties);
        }

        @Bean
        ServerProperties serverProperties(org.springframework.core.env.Environment environment) {
            Ssl ssl = new Ssl();
            ssl.setEnabled(environment.getProperty("server.ssl.enabled", Boolean.class, false));
            ServerProperties properties = new ServerProperties();
            properties.setSsl(ssl);
            return properties;
        }

        // only used by the OAuth2 chain
        @Bean
        TenantAwareTenantIdentifierFilter tenantAwareTenantIdentifierFilter(BasicAuthTenantDetailsService basicAuthTenantDetailsService,
                ToApiJsonSerializer<PlatformRequestLog> toApiJsonSerializer, ConfigurationDomainService configurationDomainService,
                CacheWritePlatformService cacheWritePlatformService, BusinessDateReadPlatformService businessDateReadPlatformService) {
            return new TenantAwareTenantIdentifierFilter(basicAuthTenantDetailsService, toApiJsonSerializer, configurationDomainService,
                    cacheWritePlatformService, businessDateReadPlatformService);
        }

        /** Accepts "token-of-&lt;username&gt;" and rejects everything else. */
        @Bean
        JwtDecoder jwtDecoder() {
            return token -> {
                if (!token.startsWith(VALID_TOKEN_PREFIX)) {
                    throw new BadJwtException("Malformed token");
                }
                return Jwt.withTokenValue(token).header("alg", "none").subject(token.substring(VALID_TOKEN_PREFIX.length())).build();
            };
        }
    }
}
