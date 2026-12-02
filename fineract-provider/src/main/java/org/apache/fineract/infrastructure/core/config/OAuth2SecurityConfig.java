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

import jakarta.servlet.Filter;
import java.util.Collection;
import java.util.List;
import org.apache.fineract.infrastructure.core.exceptionmapper.OAuth2ExceptionEntryPoint;
import org.apache.fineract.infrastructure.security.authorization.SelfServiceUserAuthorizationManager;
import org.apache.fineract.infrastructure.security.data.FineractJwtAuthenticationToken;
import org.apache.fineract.infrastructure.security.filter.TenantAwareTenantIdentifierFilter;
import org.apache.fineract.infrastructure.security.filter.TwoFactorAuthenticationFilter;
import org.apache.fineract.infrastructure.security.service.TenantAwareJpaPlatformUserDetailsService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.autoconfigure.web.ServerProperties;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.InsufficientAuthenticationException;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.authorization.SingleResultAuthorizationManager;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.DefaultSecurityFilterChain;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.RequestAuthorizationContext;
import org.springframework.security.web.authentication.AuthenticationFilter;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration
@ConditionalOnProperty("fineract.security.oauth.enabled")
@EnableMethodSecurity
public class OAuth2SecurityConfig {

    private final TwoFactorAuthenticationFilter twoFactorAuthenticationFilter;

    private final TenantAwareTenantIdentifierFilter tenantAwareTenantIdentifierFilter;

    private final TenantAwareJpaPlatformUserDetailsService userDetailsService;

    private final ServerProperties serverProperties;

    @Autowired
    public OAuth2SecurityConfig(final TwoFactorAuthenticationFilter twoFactorAuthenticationFilter,
            final TenantAwareTenantIdentifierFilter tenantAwareTenantIdentifierFilter,
            final TenantAwareJpaPlatformUserDetailsService userDetailsService, final ServerProperties serverProperties) {
        this.twoFactorAuthenticationFilter = twoFactorAuthenticationFilter;
        this.tenantAwareTenantIdentifierFilter = tenantAwareTenantIdentifierFilter;
        this.userDetailsService = userDetailsService;
        this.serverProperties = serverProperties;
    }

    private static final JwtGrantedAuthoritiesConverter jwtGrantedAuthoritiesConverter = new JwtGrantedAuthoritiesConverter();

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http //
                .securityMatcher(pathMatcher("/api/**")) //
                .csrf(AbstractHttpConfigurer::disable) // NOSONAR only creating a service that is used by non-browser
                                                       // clients
                .authorizeHttpRequests(auth -> auth //
                        .requestMatchers(pathMatcher(HttpMethod.OPTIONS, "/api/**")).access(selfServiceAware(permitAll())) //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/echo")).access(selfServiceAware(permitAll())) //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/authentication")).access(basicLoginUnavailable()) //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/self/authentication")).access(basicLoginUnavailable()) //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/self/registration")).access(selfServiceAware(permitAll())) //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/self/registration/user"))
                        .access(selfServiceAware(permitAll())) //
                        .requestMatchers(pathMatcher(HttpMethod.POST, "/api/*/twofactor/validate"))
                        .access(selfServiceAware(fullyAuthenticated())) //
                        .requestMatchers(pathMatcher("/api/*/twofactor")).access(selfServiceAware(fullyAuthenticated())) //
                        .requestMatchers(pathMatcher("/api/**"))
                        .access(selfServiceAware(allOf(fullyAuthenticated(), hasAuthority("TWOFACTOR_AUTHENTICATED"))))) //
                .exceptionHandling(exceptions -> exceptions.authenticationEntryPoint(new OAuth2ExceptionEntryPoint())) //
                .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> jwt.jwtAuthenticationConverter(authenticationConverter()))
                        .authenticationEntryPoint(new OAuth2ExceptionEntryPoint())) //
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)) //
                .addFilterAfter(tenantAwareTenantIdentifierFilter, SecurityContextHolderFilter.class) //
                .addFilterAfter(twoFactorAuthenticationFilter, BasicAuthenticationFilter.class); //

        if (serverProperties.getSsl().isEnabled()) {
            http.redirectToHttps(https -> https.requestMatchers(pathMatcher("/api/**")));
        }
        return withoutDPoPAuthenticationFilter(http.build());
    }

    /**
     * Spring Security 6.5 unconditionally adds a DPoP {@link AuthenticationFilter} to every resource server chain and
     * offers no switch for it. Only bearer tokens are supported here, so the filter is dropped.
     */
    private static SecurityFilterChain withoutDPoPAuthenticationFilter(DefaultSecurityFilterChain chain) {
        List<Filter> filters = chain.getFilters().stream().filter(filter -> !AuthenticationFilter.class.equals(filter.getClass())).toList();
        return new DefaultSecurityFilterChain(chain.getRequestMatcher(), filters);
    }

    private static AuthorizationManager<RequestAuthorizationContext> permitAll() {
        return SingleResultAuthorizationManager.permitAll();
    }

    /**
     * The HTTP Basic login resources do not exist in OAuth2 mode. Raising an authentication failure sends the request
     * to the entry point, which answers 401 with the JSON error body.
     */
    private static AuthorizationManager<RequestAuthorizationContext> basicLoginUnavailable() {
        return (authentication, context) -> {
            throw new InsufficientAuthenticationException("HTTP Basic login is not available when OAuth2 is enabled");
        };
    }

    /**
     * All rules have to pass unanimously: the given one and the self service user check.
     */
    private static AuthorizationManager<RequestAuthorizationContext> selfServiceAware(
            AuthorizationManager<RequestAuthorizationContext> manager) {
        return allOf(manager, new SelfServiceUserAuthorizationManager());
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

    private Converter<Jwt, FineractJwtAuthenticationToken> authenticationConverter() {
        return jwt -> {
            try {
                UserDetails user = userDetailsService.loadUserByUsername(jwt.getSubject());
                jwtGrantedAuthoritiesConverter.setAuthorityPrefix("");
                Collection<GrantedAuthority> authorities = jwtGrantedAuthoritiesConverter.convert(jwt);
                return new FineractJwtAuthenticationToken(jwt, authorities, user);
            } catch (UsernameNotFoundException ex) {
                throw new OAuth2AuthenticationException(new OAuth2Error(OAuth2ErrorCodes.INVALID_TOKEN), ex);
            }
        };
    }

    @Bean
    public FilterRegistrationBean<TenantAwareTenantIdentifierFilter> tenantAwareTenantIdentifierFilterRegistration() throws Exception {
        FilterRegistrationBean<TenantAwareTenantIdentifierFilter> registration = new FilterRegistrationBean<TenantAwareTenantIdentifierFilter>(
                tenantAwareTenantIdentifierFilter);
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
