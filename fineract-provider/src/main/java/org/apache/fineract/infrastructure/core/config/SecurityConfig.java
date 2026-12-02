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

import static org.springframework.security.authorization.AuthenticatedAuthorizationManager.fullyAuthenticated;
import static org.springframework.security.authorization.AuthorityAuthorizationManager.hasAuthority;
import static org.springframework.security.authorization.AuthorizationManagers.allOf;

import org.apache.fineract.infrastructure.businessdate.service.BusinessDateReadPlatformService;
import org.apache.fineract.infrastructure.cache.service.CacheWritePlatformService;
import org.apache.fineract.infrastructure.configuration.domain.ConfigurationDomainService;
import org.apache.fineract.infrastructure.core.serialization.ToApiJsonSerializer;
import org.apache.fineract.infrastructure.instancemode.filter.FineractInstanceModeApiFilter;
import org.apache.fineract.infrastructure.security.data.PlatformRequestLog;
import org.apache.fineract.infrastructure.security.filter.TenantAwareBasicAuthenticationFilter;
import org.apache.fineract.infrastructure.security.filter.TwoFactorAuthenticationFilter;
import org.apache.fineract.infrastructure.security.service.BasicAuthTenantDetailsService;
import org.apache.fineract.infrastructure.security.service.TenantAwareJpaPlatformUserDetailsService;
import org.apache.fineract.notification.service.NotificationReadPlatformService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.autoconfigure.web.ServerProperties;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.www.BasicAuthenticationEntryPoint;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration
@ConditionalOnProperty("fineract.security.basicauth.enabled")
@EnableMethodSecurity
public class SecurityConfig {

    private final TenantAwareJpaPlatformUserDetailsService userDetailsService;

    private final TwoFactorAuthenticationFilter twoFactorAuthenticationFilter;

    private final FineractInstanceModeApiFilter fineractInstanceModeApiFilter;

    private final FineractProperties fineractProperties;

    private final ServerProperties serverProperties;

    @Autowired
    public SecurityConfig(final TenantAwareJpaPlatformUserDetailsService userDetailsService,
            final TwoFactorAuthenticationFilter twoFactorAuthenticationFilter,
            final FineractInstanceModeApiFilter fineractInstanceModeApiFilter, final FineractProperties fineractProperties,
            final ServerProperties serverProperties) {
        this.userDetailsService = userDetailsService;
        this.twoFactorAuthenticationFilter = twoFactorAuthenticationFilter;
        this.fineractInstanceModeApiFilter = fineractInstanceModeApiFilter;
        this.fineractProperties = fineractProperties;
        this.serverProperties = serverProperties;
    }

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http, TenantAwareBasicAuthenticationFilter tenantAwareBasicAuthenticationFilter)
            throws Exception {
        http //
                .securityMatcher(pathMatcher("/api/**")) //
                .csrf(AbstractHttpConfigurer::disable) // NOSONAR only creating a service that is used by non-browser
                                                       // clients
                .authorizeHttpRequests(auth -> auth //
                        .requestMatchers(pathMatcher(HttpMethod.OPTIONS, "/api/**")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/echo")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/authentication")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/self/authentication")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/self/registration")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/self/registration/user")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.PUT, "/api/*/instance-mode")).permitAll() //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/twofactor/validate")).fullyAuthenticated() //
                        .requestMatchers(pathMatcher("/api/*/twofactor")).fullyAuthenticated() //
                        .requestMatchers(pathMatcher("/api/**"))
                        .access(allOf(fullyAuthenticated(), hasAuthority("TWOFACTOR_AUTHENTICATED")))) //
                .httpBasic(basic -> basic.authenticationEntryPoint(basicAuthenticationEntryPoint())) //
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)) //
                .addFilterAfter(fineractInstanceModeApiFilter, SecurityContextHolderFilter.class) //
                .addFilterAfter(tenantAwareBasicAuthenticationFilter, FineractInstanceModeApiFilter.class) //
                .addFilterAfter(twoFactorAuthenticationFilter, BasicAuthenticationFilter.class); //

        if (serverProperties.getSsl().isEnabled()) {
            http.redirectToHttps(https -> https.requestMatchers(pathMatcher("/api/**")));
        }
        return http.build();
    }

    @Bean
    public TenantAwareBasicAuthenticationFilter tenantAwareBasicAuthenticationFilter(
            ToApiJsonSerializer<PlatformRequestLog> toApiJsonSerializer, ConfigurationDomainService configurationDomainService,
            CacheWritePlatformService cacheWritePlatformService, NotificationReadPlatformService notificationReadPlatformService,
            BasicAuthTenantDetailsService basicAuthTenantDetailsService, BusinessDateReadPlatformService businessDateReadPlatformService)
            throws Exception {
        return new TenantAwareBasicAuthenticationFilter(authenticationManager(), basicAuthenticationEntryPoint(), toApiJsonSerializer,
                configurationDomainService, cacheWritePlatformService, notificationReadPlatformService, basicAuthTenantDetailsService,
                businessDateReadPlatformService);
    }

    @Bean
    public BasicAuthenticationEntryPoint basicAuthenticationEntryPoint() {
        BasicAuthenticationEntryPoint basicAuthenticationEntryPoint = new BasicAuthenticationEntryPoint();
        basicAuthenticationEntryPoint.setRealmName("Fineract Platform API");
        return basicAuthenticationEntryPoint;
    }

    @Bean(name = "customAuthenticationProvider")
    public DaoAuthenticationProvider authProvider() {
        DaoAuthenticationProvider authProvider = new DaoAuthenticationProvider(userDetailsService);
        authProvider.setPasswordEncoder(passwordEncoder());
        return authProvider;
    }

    private static RequestMatcher pathMatcher(String pattern) {
        return PathPatternRequestMatcher.withDefaults().matcher(pattern);
    }

    private static RequestMatcher pathMatcher(HttpMethod method, String pattern) {
        return PathPatternRequestMatcher.withDefaults().matcher(method, pattern);
    }

    @Bean
    public PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    public AuthenticationManager authenticationManager() {
        ProviderManager providerManager = new ProviderManager(authProvider());
        providerManager.setEraseCredentialsAfterAuthentication(false);
        return providerManager;
    }

    @Bean
    public FilterRegistrationBean<TenantAwareBasicAuthenticationFilter> tenantAwareBasicAuthenticationFilterRegistration(
            TenantAwareBasicAuthenticationFilter tenantAwareBasicAuthenticationFilter) throws Exception {
        FilterRegistrationBean<TenantAwareBasicAuthenticationFilter> registration = new FilterRegistrationBean<TenantAwareBasicAuthenticationFilter>(
                tenantAwareBasicAuthenticationFilter);
        registration.setEnabled(false);
        return registration;
    }

    @Bean
    public FilterRegistrationBean<TwoFactorAuthenticationFilter> twoFactorAuthenticationFilterRegistration() {
        FilterRegistrationBean<TwoFactorAuthenticationFilter> registration = new FilterRegistrationBean<TwoFactorAuthenticationFilter>(
                twoFactorAuthenticationFilter);
        registration.setEnabled(false);
        return registration;
    }
}
